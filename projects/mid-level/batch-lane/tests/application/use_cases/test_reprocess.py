"""Tests that a date or origin can be replayed without rewriting the rest."""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from application.use_cases.attach_file import attach_file
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.ingest_source import ingest_source
from application.use_cases.reprocess import reprocess
from application.use_cases.run_job import run_job
from domain.enums import SourceName
from domain.exceptions import FileRefusal
import pytest

START = datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)


def _two_days(database, folder):
    (folder / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (folder / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
        "COL-2,CL-1,North,Marina Costa,pending,2026-12-02,,2026-12-02\n"
    )
    attach_file(database, str(folder / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(folder / "collections.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START)


def test_reprocess_requires_a_date_or_a_source(tmp_path):
    with pytest.raises(FileRefusal, match="date or a source"):
        reprocess(str(tmp_path / "lane.sqlite"), str(tmp_path / "out"))


def test_reprocess_date_leaves_the_other_day(database, rows, output_dir, tmp_path):
    """Reprocessing one day keeps the other day's execution_version."""
    _two_days(database, tmp_path)
    first = build_consolidated(database, str(output_dir), clock=lambda: START)
    later = reprocess(
        database,
        str(output_dir),
        day="2026-12-02",
        clock=lambda: START + timedelta(minutes=5),
    )
    assert later["kind"] == "date"
    assert later["dates"] == ["2026-12-02"]
    stored = rows(
        "SELECT code, execution_version FROM daily_operations ORDER BY code"
    )
    by_code = {row["code"]: row["execution_version"] for row in stored}
    assert by_code["COL-1"] == first["execution_version"]
    assert by_code["COL-2"] == later["execution_version"]
    assert by_code["COL-1"] != by_code["COL-2"]


def test_reprocess_source_skips_unchanged_payloads(database, rows, output_dir, tmp_path):
    """A second origin load with the same payloads does not rewrite dates."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    run_job(database, clock=lambda: START)
    first = build_consolidated(database, str(output_dir), clock=lambda: START)
    later = reprocess(
        database,
        str(output_dir),
        source_name=SourceName.COLLECTIONS_API.value,
        clock=lambda: START + timedelta(minutes=5),
    )
    assert later["ingested"] == 0
    assert later["dates"] == []
    stored = rows("SELECT DISTINCT execution_version FROM daily_operations")
    assert [row["execution_version"] for row in stored] == [first["execution_version"]]


def test_reprocess_source_rewrites_only_the_touched_date(database, rows, output_dir, tmp_path):
    """A changed collection only refreshes that collection's operation_date."""
    ingest_source(database, SourceName.CLIENTS_DB.value, clock=lambda: START)
    ingest_source(database, SourceName.COLLECTIONS_API.value, clock=lambda: START)
    run_job(database, clock=lambda: START)
    first = build_consolidated(database, str(output_dir), clock=lambda: START)
    source = Path(__file__).resolve().parents[3] / "data" / "sources" / "api" / "collections-api.json"
    copy = tmp_path / "collections-api.json"
    payload = json.loads(source.read_text(encoding="utf-8"))
    for row in payload:
        if row["collection_code"] == "COL-2401":
            row["owner"] = "Other Desk"
    copy.write_text(json.dumps(payload), encoding="utf-8")
    later = reprocess(
        database,
        str(output_dir),
        source_name=SourceName.COLLECTIONS_API.value,
        path=str(copy),
        clock=lambda: START + timedelta(minutes=5),
    )
    assert later["ingested"] == 1
    assert later["dates"] == ["2026-12-01"]
    stored = rows(
        "SELECT collection_code, owner FROM collections "
        "WHERE collection_code IN ('COL-2401', 'COL-2402')"
    )
    by_code = {row["collection_code"]: row for row in stored}
    assert by_code["COL-2401"]["owner"] == "Other Desk"
    ops = rows(
        "SELECT code, execution_version, operation_date FROM daily_operations "
        "WHERE code IN ('COL-2401', 'COL-2402')"
    )
    versions = {row["code"]: row["execution_version"] for row in ops}
    assert versions["COL-2401"] == later["execution_version"]
    assert versions["COL-2402"] == first["execution_version"]


def test_reprocess_rejects_a_bad_date(tmp_path):
    with pytest.raises(FileRefusal, match="YYYY-MM-DD"):
        reprocess(str(tmp_path / "lane.sqlite"), str(tmp_path / "out"), day="12/01")


def test_reprocess_rejects_an_impossible_calendar_date(tmp_path):
    with pytest.raises(FileRefusal, match="YYYY-MM-DD"):
        reprocess(str(tmp_path / "lane.sqlite"), str(tmp_path / "out"), day="2026-13-40")
