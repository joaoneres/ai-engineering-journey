"""Tests the CSV files and the daily table built from valid rows."""

import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow.parquet as pq

from application.use_cases.attach_file import attach_file
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.ingest_source import ingest_source
from application.use_cases.run_job import run_job
from domain.enums import SourceName
from infrastructure.files.write_partitions import processed_directory

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "data" / "sources" / "raw"
START = datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)


def _csv(path):
    """Read one consolidated CSV as a list of dictionaries."""
    with path.open(newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def _load_fixture(database, folder):
    """Write the smallest fixture set and run the queue pass."""
    (folder / "units.csv").write_text(
        "unit_code,region\n"
        "Manaus Hub,North\n"
    )
    (folder / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (folder / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        "COL-2,CL-1,North,Marina Costa,pending,2026-12-01,,2026-12-01\n"
    )
    (folder / "deliveries.csv").write_text(
        "delivery_id,collection_code,client_code,region,unit,channel,delivered_at,original_deadline,final_status,late,success\n"
        "DEL-1,COL-1,CL-1,South,Manaus Hub,road,2026-12-02,2026-12-01,delivered,true,true\n"
    )
    (folder / "occurrences.json").write_text(json.dumps([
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
    for name, table in (
        ("clients.csv", "clients"),
        ("units.csv", "units"),
        ("collections.csv", "collections"),
        ("deliveries.csv", "deliveries"),
        ("occurrences.json", "occurrences"),
    ):
        attach_file(database, str(folder / name), table, clock=lambda: START)
    run_job(database, clock=lambda: START)


def test_no_valid_rows_writes_a_zero_log_and_no_date_folder(database, rows, output_dir):
    """With no valid row, the log stays at zero and no date folder is created."""
    result = build_consolidated(database, str(output_dir), clock=lambda: START)
    assert result["rows_read"] == 0
    assert result["rows_written"] == 0
    assert result["rows_rejected"] == 0
    assert result["dates"] == []
    assert not output_dir.exists()
    assert not processed_directory(output_dir).exists()
    assert rows("SELECT id FROM daily_operations") == []
    log = rows("SELECT rows_read, rows_written, rows_rejected FROM run_log")
    assert log == [{"rows_read": 0, "rows_written": 0, "rows_rejected": 0}]


def test_detail_keeps_every_valid_row_and_uses_the_collection_date(database, rows, output_dir, tmp_path):
    """Every valid row is kept in the detail, filed under the collection date."""
    _load_fixture(database, tmp_path)
    result = build_consolidated(database, str(output_dir), clock=lambda: START)
    assert result["rows_read"] == 6
    assert result["rows_written"] == 4
    assert result["dates"] == ["2026-12-01"]
    detail = _csv(output_dir / "2026-12-01" / "daily_operations.csv")
    assert [row["record_type"] + " " + row["code"] for row in detail] == [
        "collection COL-1",
        "collection COL-2",
        "delivery DEL-1",
        "occurrence OCC-1",
    ]
    delivery = detail[2]
    assert delivery["unit_code"] == "Manaus Hub"
    assert delivery["region"] == "North"
    assert detail[0]["unit_code"] == ""
    assert delivery["client_code"] == "CL-1"
    assert delivery["client_name"] == "North Market"
    assert delivery["collection_code"] == "COL-1"
    assert delivery["status"] == "delivered"
    assert delivery["operation_date"] == "2026-12-01"
    assert delivery["execution_version"] == result["execution_version"]
    totals = _csv(output_dir / "2026-12-01" / "daily_totals.csv")
    assert len(totals) == 1
    assert totals[0]["collections"] == "2"
    assert totals[0]["late_deliveries"] == "1"
    assert totals[0]["completed_deliveries"] == "1"
    assert totals[0]["occurrences"] == "1"
    status = _csv(output_dir / "2026-12-01" / "daily_status.csv")
    assert [(row["record_type"], row["status"], row["total"]) for row in status] == [
        ("collection", "collected", "1"),
        ("collection", "pending", "1"),
        ("delivery", "delivered", "1"),
        ("occurrence", "open", "1"),
    ]
    assert all(row["region"] == "North" and row["client_code"] == "CL-1" for row in status)
    performance = _csv(output_dir / "2026-12-01" / "daily_performance.csv")
    assert len(performance) == 1
    assert performance[0]["deliveries"] == "1"
    assert performance[0]["late_rate"] == "1.0000"
    assert performance[0]["completion_rate"] == "1.0000"
    stored = rows(
        "SELECT record_type, code, unit_code, execution_version FROM daily_operations ORDER BY id"
    )
    assert [(row["record_type"], row["code"], row["unit_code"]) for row in stored] == [
        ("collection", "COL-1", ""),
        ("collection", "COL-2", ""),
        ("delivery", "DEL-1", "Manaus Hub"),
        ("occurrence", "OCC-1", ""),
    ]
    assert all(row["execution_version"] == result["execution_version"] for row in stored)


def test_processed_parquet_is_partitioned_by_date_region_status_and_domain(
    database, output_dir, tmp_path
):
    """The processed layer stores detail rows in Hive-style Parquet partitions."""
    _load_fixture(database, tmp_path)
    build_consolidated(database, str(output_dir), clock=lambda: START)
    root = processed_directory(output_dir)
    collected = (
        root
        / "date=2026-12-01"
        / "region=North"
        / "status=collected"
        / "domain=collection"
        / "part.parquet"
    )
    assert collected.is_file()
    rows = pq.ParquetFile(str(collected)).read().to_pylist()
    assert [row["code"] for row in rows] == ["COL-1"]
    parts = {path.parent.parent.name for path in root.rglob("part.parquet")}
    assert "status=collected" in parts
    assert "status=pending" in parts
    assert "status=delivered" in parts
    assert "status=open" in parts
    later = build_consolidated(
        database,
        str(output_dir),
        clock=lambda: START + timedelta(minutes=5),
    )
    refreshed = pq.ParquetFile(str(collected)).read().to_pylist()
    assert all(row["execution_version"] == later["execution_version"] for row in refreshed)


def test_running_again_replaces_the_date_files(database, rows, write, output_dir, tmp_path):
    """Running again replaces the written date and drops leftover dates with no live fact."""
    _load_fixture(database, tmp_path)
    build_consolidated(database, str(output_dir), clock=lambda: START)
    later = build_consolidated(
        database,
        str(output_dir),
        clock=lambda: START + timedelta(minutes=5),
    )
    detail = _csv(output_dir / "2026-12-01" / "daily_operations.csv")
    status = _csv(output_dir / "2026-12-01" / "daily_status.csv")
    performance = _csv(output_dir / "2026-12-01" / "daily_performance.csv")
    assert all(row["execution_version"] == later["execution_version"] for row in detail)
    assert all(row["execution_version"] == later["execution_version"] for row in status)
    assert all(row["execution_version"] == later["execution_version"] for row in performance)
    write(
        "INSERT INTO daily_operations (record_type, code, collection_code, client_code, client_name, unit_code, region, status, operation_date, execution_version) VALUES ('collection', 'OLD', 'OLD', 'CL-9', 'Old', '', 'South', 'pending', '2026-11-01', 'kept')"
    )
    kept = build_consolidated(
        database,
        str(output_dir),
        clock=lambda: START + timedelta(minutes=10),
    )
    stored = rows(
        "SELECT operation_date, execution_version FROM daily_operations ORDER BY operation_date, id"
    )
    november = [row for row in stored if row["operation_date"] == "2026-11-01"]
    december = [row for row in stored if row["operation_date"] == "2026-12-01"]
    assert november == []
    assert len(december) == 4
    assert all(row["execution_version"] == kept["execution_version"] for row in december)
    assert kept["rows_written"] == 4


def test_sample_files_file_a_delivery_under_the_collection_date(database, rows, output_dir):
    """The sample files file a delivery under the collection date."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    ingest_source(database, SourceName.DELIVERIES_FILE.value, clock=lambda: START)
    ingest_source(database, SourceName.DRIVERS_JSON.value, clock=lambda: START)
    attach_file(database, str(RAW / "units.csv"), "units", clock=lambda: START)
    run_job(database, clock=lambda: START)
    result = build_consolidated(database, str(output_dir), clock=lambda: START)
    assert result["rows_read"] == 35
    assert result["rows_written"] == 22
    with (ROOT / "data" / "sources" / "api" / "collections-api.json").open(encoding="utf-8") as handle:
        collections = json.load(handle)
    collection = next(row for row in collections if row["collection_code"] == "COL-2401")
    detail = _csv(output_dir / collection["operation_date"] / "daily_operations.csv")
    delivery = next(row for row in detail if row["code"] == "DEL-9001")
    assert delivery["unit_code"] == "Manaus Hub"
    assert delivery["operation_date"] == collection["operation_date"]
    assert len(rows("SELECT id FROM daily_operations")) == 22
    assert collection["operation_date"] != "2026-12-02"
    assert delivery["region"] == collection["region"]


def test_a_group_without_deliveries_leaves_the_rates_empty(database, output_dir, tmp_path):
    """A group with no deliveries leaves the rates empty."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START)
    build_consolidated(database, str(output_dir), clock=lambda: START)
    performance = _csv(output_dir / "2026-12-01" / "daily_performance.csv")
    assert performance[0]["deliveries"] == "0"
    assert performance[0]["late_rate"] == ""
    assert performance[0]["completion_rate"] == ""


def test_a_row_for_a_closed_date_is_marked_late_arrival(database, rows, output_dir, tmp_path):
    """A fact for a date already in daily_operations is kept and marked late_arrival."""
    _load_fixture(database, tmp_path)
    build_consolidated(database, str(output_dir), clock=lambda: START)
    (tmp_path / "late-collection.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-9,CL-1,North,Marina Costa,pending,2026-12-01,,2026-12-01\n"
    )
    attach_file(
        database,
        str(tmp_path / "late-collection.csv"),
        "collections",
        clock=lambda: START + timedelta(days=2),
    )
    run_job(database, clock=lambda: START + timedelta(days=2))
    late = rows("SELECT late_arrival FROM collections WHERE collection_code = 'COL-9'")[0]
    early = rows("SELECT late_arrival FROM collections WHERE collection_code = 'COL-1'")[0]
    intake = rows(
        "SELECT late_arrival FROM raw_intake WHERE raw_payload LIKE '%COL-9%'"
    )[0]
    assert late["late_arrival"] == 1
    assert early["late_arrival"] == 0
    assert intake["late_arrival"] == 1
    build_consolidated(database, str(output_dir), clock=lambda: START + timedelta(days=2))
    detail = _csv(output_dir / "2026-12-01" / "daily_operations.csv")
    marked = next(row for row in detail if row["code"] == "COL-9")
    kept = next(row for row in detail if row["code"] == "COL-1")
    assert marked["late_arrival"] == "1"
    assert kept["late_arrival"] == "0"


def test_a_moved_date_leaves_the_old_folder(database, rows, output_dir, tmp_path):
    """A collection that changes operation_date leaves the old date folder."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START)
    build_consolidated(database, str(output_dir), clock=lambda: START)
    assert (output_dir / "2026-12-01").is_dir()
    (tmp_path / "moved.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date,change\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-05,2026-12-05,2026-12-05,update\n"
    )
    attach_file(
        database,
        str(tmp_path / "moved.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    run_job(database, clock=lambda: START + timedelta(minutes=2))
    build_consolidated(database, str(output_dir), clock=lambda: START + timedelta(minutes=2))
    assert not (output_dir / "2026-12-01").exists()
    assert (output_dir / "2026-12-05" / "daily_operations.csv").is_file()
    stored = rows("SELECT operation_date FROM daily_operations")
    assert [row["operation_date"] for row in stored] == ["2026-12-05"]
    processed = processed_directory(output_dir)
    assert not (processed / "date=2026-12-01").exists()
    assert (processed / "date=2026-12-05").is_dir()


def test_a_deleted_fact_drops_an_empty_date(database, rows, output_dir, tmp_path):
    """Deleting the last fact of a date removes that date from the final layer."""
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        "COL-2,CL-1,North,Marina Costa,pending,2026-12-02,,2026-12-02\n"
    )
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START)
    build_consolidated(database, str(output_dir), clock=lambda: START)
    (tmp_path / "delete.csv").write_text("collection_code,change\nCOL-2,delete\n")
    attach_file(
        database,
        str(tmp_path / "delete.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    run_job(database, clock=lambda: START + timedelta(minutes=2))
    build_consolidated(database, str(output_dir), clock=lambda: START + timedelta(minutes=2))
    assert (output_dir / "2026-12-01").is_dir()
    assert not (output_dir / "2026-12-02").exists()
    dates = rows("SELECT DISTINCT operation_date FROM daily_operations")
    assert [row["operation_date"] for row in dates] == ["2026-12-01"]
