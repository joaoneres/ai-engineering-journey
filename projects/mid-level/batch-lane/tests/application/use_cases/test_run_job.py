"""Tests one intake queue pass, from attach through the run log."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from application.use_cases.attach_file import attach_file
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.ingest_source import ingest_source
from application.use_cases.run_job import run_job
from domain.enums import SourceName

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "sources" / "raw"
START = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)


def test_sample_files_load_in_one_pass(database, rows, counts):
    """The sample files load in one pass."""
    ingest_source(database, SourceName.DRIVERS_JSON.value, clock=lambda: START)
    ingest_source(database, SourceName.DELIVERIES_FILE.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    attach_file(database, str(RAW / "units.csv"), "units", clock=lambda: START)
    result = run_job(database, clock=lambda: START + timedelta(minutes=1))
    assert result["rows_read"] == result["rows_written"] + result["rows_rejected"]
    assert result["execution_version"] == result["started_at"]
    assert result["rows_rejected"] == 0
    found = counts()
    assert found["clients"] == 8
    assert found["units"] == 5
    assert found["drivers"] == 3
    assert found["collections"] == 10
    assert found["tickets"] == 3
    assert found["deliveries"] == 6
    assert found["routes"] == 3
    assert found["occurrences"] == 6
    client = rows("SELECT active FROM clients WHERE client_code = 'CL-1001'")[0]
    assert client["active"] == 1
    delivery = rows("SELECT late, success, unit_id FROM deliveries WHERE delivery_id = 'DEL-9001'")[0]
    assert delivery["unit_id"] is not None
    assert delivery["late"] == 0
    assert delivery["success"] == 1
    intake = rows("SELECT status, rejection_reason, next_eligible_at FROM raw_intake")
    assert all(row["status"] == "valid" for row in intake)
    assert all(row["rejection_reason"] is None for row in intake)
    assert all(row["next_eligible_at"] is None for row in intake)
    log = rows("SELECT stage, rows_read FROM run_log ORDER BY id")
    assert [row["stage"] for row in log[-3:]] == ["validation", "transformation", "load"]
    assert log[-3]["rows_read"] == result["rows_read"]


def test_missing_parent_waits_and_then_loads(database, rows, counts):
    """A child with no parent waits, then loads when the parent arrives."""
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    first = run_job(database, clock=lambda: START)
    assert first["rows_read"] == 10
    assert first["rows_written"] == 0
    assert first["rows_rejected"] == 0
    assert first["rows_delayed"] == 10
    delayed = rows("SELECT stage, rows_delayed FROM run_log WHERE stage = 'validation'")
    assert delayed[0]["rows_delayed"] == 10
    waiting = rows("SELECT attempt_count, next_eligible_at, rejection_reason, status FROM raw_intake")
    assert all(row["status"] == "pending" for row in waiting)
    assert all(row["attempt_count"] == 1 for row in waiting)
    assert all(row["rejection_reason"].startswith("parent not found:") for row in waiting)
    second = run_job(database, clock=lambda: START + timedelta(minutes=4))
    assert second["rows_read"] == 0
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    third = run_job(database, clock=lambda: START + timedelta(minutes=5))
    assert third["rows_written"] == 21
    assert counts()["collections"] == 10
    loaded = rows("SELECT rejection_reason, status FROM raw_intake WHERE target_table = 'collections'")
    assert all(row["status"] == "valid" and row["rejection_reason"] is None for row in loaded)


def test_a_new_parent_pulls_waiting_children_to_the_front(database, rows, tmp_path):
    """A new parent pulls its waiting children to the front of their group."""
    (tmp_path / "clients-ready.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-2,South Market,retail,Porto Alegre,RS,South,true\n"
    )
    (tmp_path / "clients-late.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (tmp_path / "waiting.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-WAIT,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        "COL-OTHER,CL-9,South,Marina Costa,pending,2026-12-01,,2026-12-01\n"
    )
    (tmp_path / "ready.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-READY,CL-2,South,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(database, str(tmp_path / "clients-ready.csv"), "clients", clock=lambda: START)
    run_job(database, clock=lambda: START)
    attach_file(database, str(tmp_path / "waiting.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START + timedelta(seconds=1))
    attach_file(database, str(tmp_path / "ready.csv"), "collections", clock=lambda: START + timedelta(seconds=2))
    attach_file(database, str(tmp_path / "clients-late.csv"), "clients", clock=lambda: START + timedelta(seconds=3))
    result = run_job(database, clock=lambda: START + timedelta(minutes=1))
    assert result["rows_written"] == 3
    assert result["rows_rejected"] == 0
    order = rows("SELECT collection_code FROM collections ORDER BY id")
    assert [row["collection_code"] for row in order] == ["COL-WAIT", "COL-READY"]
    other = rows("SELECT status, next_eligible_at FROM raw_intake WHERE raw_payload LIKE '%COL-OTHER%'")[0]
    assert other["status"] == "pending"
    assert other["next_eligible_at"] is not None


def test_duplicate_and_bad_value_are_rejected_without_retry(database, rows, counts, tmp_path):
    """A bad value is rejected with no retry. The same file is not attached twice."""
    bad = tmp_path / "bad.csv"
    bad.write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,maybe\n"
        "CL-2,,retail,Recife,PE,Northeast,true\n"
    )
    attach_file(database, str(bad), "clients", clock=lambda: START)
    result = run_job(database, clock=lambda: START)
    assert result["rows_written"] == 0
    assert result["rows_rejected"] == 2
    reasons = rows("SELECT rejection_reason, attempt_count FROM raw_intake ORDER BY id")
    assert reasons[0]["rejection_reason"] == "invalid type: active"
    assert reasons[1]["rejection_reason"] == "missing field: name"
    assert all(row["attempt_count"] == 0 for row in reasons)
    good = tmp_path / "good.csv"
    good.write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    attach_file(database, str(good), "clients", clock=lambda: START + timedelta(seconds=1))
    again = run_job(database, clock=lambda: START + timedelta(seconds=2))
    assert again["rows_written"] == 1
    skipped = attach_file(database, str(good), "clients", clock=lambda: START + timedelta(seconds=3))
    assert skipped == 0
    duplicate = run_job(database, clock=lambda: START + timedelta(seconds=4))
    assert duplicate["rows_read"] == 0
    assert duplicate["rows_rejected"] == 0
    assert counts()["clients"] == 1


def test_missing_unit_stays_pending(database, rows, counts, tmp_path):
    """A delivery with a missing unit stays pending."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    (tmp_path / "deliveries.csv").write_text(
        "delivery_id,collection_code,client_code,region,unit,channel,delivered_at,original_deadline,final_status,late,success\n"
        "DEL-1,COL-1,CL-1,North,Unknown Hub,road,2026-12-01,2026-12-01,delivered,false,true\n"
    )
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    attach_file(database, str(tmp_path / "deliveries.csv"), "deliveries", clock=lambda: START)
    result = run_job(database, clock=lambda: START)
    assert result["rows_written"] == 2
    assert result["rows_rejected"] == 0
    waiting = rows("SELECT status, attempt_count, rejection_reason FROM raw_intake WHERE target_table = 'deliveries'")[0]
    assert waiting["status"] == "pending"
    assert waiting["attempt_count"] == 1
    assert waiting["rejection_reason"] == "parent not found: unit Unknown Hub"
    assert counts()["deliveries"] == 0


def test_value_outside_an_enum_is_rejected(database, rows, counts, tmp_path):
    """A value outside an enum is rejected with no retry."""
    bad = tmp_path / "collections.csv"
    bad.write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,Norte,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(database, str(bad), "collections", clock=lambda: START)
    result = run_job(database, clock=lambda: START)
    assert result["rows_written"] == 0
    assert result["rows_rejected"] == 1
    row = rows("SELECT rejection_reason, attempt_count, status FROM raw_intake")[0]
    assert row["status"] == "rejected"
    assert row["rejection_reason"] == "invalid type: region"
    assert row["attempt_count"] == 0
    assert counts()["collections"] == 0


def test_occurrence_without_delivery_can_be_valid(database, rows, tmp_path):
    """An occurrence with no delivery can still be valid."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,false\n"
    )
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    (tmp_path / "occurrences.json").write_text(json.dumps([
        {
            "occurrence_id": "OCC-1",
            "collection_code": "COL-1",
            "type": "delay",
            "description": "Held at the gate.",
            "timestamp": "2026-12-03T14:10:00",
            "owner": "Bruno Alves",
            "severity": "high",
            "resolution_status": "open",
        }
    ]))
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    attach_file(database, str(tmp_path / "occurrences.json"), "occurrences", clock=lambda: START)
    result = run_job(database, clock=lambda: START)
    assert result["rows_rejected"] == 0
    assert result["rows_written"] == 3
    row = rows("SELECT delivery_id FROM occurrences")[0]
    assert row["delivery_id"] is None


def test_a_later_item_date_wins_across_two_origins(database, rows, tmp_path):
    """The same collection from attach and the API keeps the later operation_date."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-2401,CL-1001,North,Marina Costa,collected,2026-12-10,2026-12-10,2026-12-10\n"
    )
    attach_file(
        database,
        str(tmp_path / "collections.csv"),
        "collections",
        clock=lambda: START,
    )
    ingest_source(
        database,
        SourceName.COLLECTIONS_API.value,
        clock=lambda: START + timedelta(minutes=1),
    )
    result = run_job(database, clock=lambda: START + timedelta(minutes=2))
    assert result["rows_rejected"] == 0
    assert result["rows_deduplicated"] == 1
    stored = rows(
        "SELECT operation_date FROM collections WHERE collection_code = 'COL-2401'"
    )[0]
    assert stored["operation_date"] == "2026-12-10"
    statuses = rows(
        "SELECT status FROM raw_intake WHERE raw_payload LIKE '%COL-2401%'"
    )
    assert sorted(row["status"] for row in statuses) == ["deduplicated", "valid"]
    assert len(rows("SELECT id FROM collections")) == 10


def test_a_later_ingest_wins_when_the_item_date_ties(database, rows, tmp_path):
    """When operation_date matches, the later ingest replaces the stored row."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    run_job(database, clock=lambda: START)
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-2401,CL-1001,North,Other Desk,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(
        database,
        str(tmp_path / "collections.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    result = run_job(database, clock=lambda: START + timedelta(minutes=2))
    assert result["rows_updated"] == 1
    assert result["rows_deduplicated"] == 0
    stored = rows("SELECT owner FROM collections WHERE collection_code = 'COL-2401'")[0]
    assert stored["owner"] == "Other Desk"
    statuses = rows(
        "SELECT status FROM raw_intake WHERE raw_payload LIKE '%COL-2401%'"
    )
    assert sorted(row["status"] for row in statuses) == ["deduplicated", "valid"]


def test_a_logical_delete_keeps_the_row(database, rows, output_dir, tmp_path):
    """A delete change marks the row and leaves it out of the consolidated day."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        "COL-2,CL-1,North,Marina Costa,pending,2026-12-01,,2026-12-01\n"
    )
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START)
    (tmp_path / "delete.csv").write_text(
        "collection_code,change\n"
        "COL-1,delete\n"
    )
    attach_file(
        database,
        str(tmp_path / "delete.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    result = run_job(database, clock=lambda: START + timedelta(minutes=2))
    assert result["rows_updated"] == 1
    stored = rows("SELECT deleted FROM collections ORDER BY collection_code")
    assert stored[0]["deleted"] == 1
    assert stored[1]["deleted"] == 0
    assert len(rows("SELECT id FROM collections")) == 2
    build_consolidated(database, str(output_dir), clock=lambda: START + timedelta(minutes=2))
    detail = rows(
        "SELECT code FROM daily_operations WHERE record_type = 'collection' ORDER BY code"
    )
    assert [row["code"] for row in detail] == ["COL-2"]


def test_a_child_waits_when_the_parent_is_deleted(database, rows, tmp_path):
    """A ticket does not bind to a client that was logically deleted."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    run_job(database, clock=lambda: START)
    (tmp_path / "delete.csv").write_text("client_code,change\nCL-1,delete\n")
    attach_file(
        database,
        str(tmp_path / "delete.csv"),
        "clients",
        clock=lambda: START + timedelta(minutes=1),
    )
    run_job(database, clock=lambda: START + timedelta(minutes=1))
    (tmp_path / "tickets.csv").write_text(
        "ticket_code,client_code,region\nTCK-1,CL-1,North\n"
    )
    attach_file(
        database,
        str(tmp_path / "tickets.csv"),
        "tickets",
        clock=lambda: START + timedelta(minutes=2),
    )
    result = run_job(database, clock=lambda: START + timedelta(minutes=2))
    assert result["rows_delayed"] == 1
    assert rows("SELECT id FROM tickets") == []


def test_an_older_change_does_not_overwrite_the_newer_row(database, rows, tmp_path):
    """An older operation_date does not replace a newer stored collection."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    run_job(database, clock=lambda: START)
    (tmp_path / "stale.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date,change\n"
        "COL-2401,CL-1001,North,Old Desk,collected,2026-11-01,2026-11-01,2026-11-01,update\n"
    )
    attach_file(
        database,
        str(tmp_path / "stale.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    result = run_job(database, clock=lambda: START + timedelta(minutes=2))
    assert result["rows_deduplicated"] == 1
    stored = rows(
        "SELECT owner, operation_date FROM collections WHERE collection_code = 'COL-2401'"
    )[0]
    assert stored["owner"] == "Marina Costa"
    assert stored["operation_date"] == "2026-12-01"


def test_empty_queue_still_writes_a_log(database, rows):
    """An empty queue still writes one run-log row per stage."""
    result = run_job(database, clock=lambda: START)
    assert result["rows_read"] == 0
    assert result["rows_written"] == 0
    assert result["rows_rejected"] == 0
    assert len(rows("SELECT id FROM run_log")) == 3
