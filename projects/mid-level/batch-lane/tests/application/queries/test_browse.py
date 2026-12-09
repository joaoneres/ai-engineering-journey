"""Tests for the reads that feed the screens."""

from datetime import datetime, timedelta, timezone

from application.queries.browse import list_daily_operations
from application.queries.browse import list_intake
from application.queries.browse import list_records
from application.queries.browse import list_runs
from application.use_cases.attach_file import attach_file
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.run_job import run_job

START = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)


def _load(database, output_dir, tmp_path):
    """Attach a client and a collection, run the pass, and consolidate."""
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


def test_list_records_returns_the_destination_rows(database, output_dir, tmp_path):
    """List the rows stored in the requested table."""
    _load(database, output_dir, tmp_path)
    found = list_records(database, "clients")
    assert [row["client_code"] for row in found] == ["CL-1"]


def test_list_records_hides_deleted_rows(database, output_dir, tmp_path):
    """A logical delete leaves the row out of the browse list."""
    _load(database, output_dir, tmp_path)
    (tmp_path / "delete.csv").write_text("client_code,change\nCL-1,delete\n")
    attach_file(
        database,
        str(tmp_path / "delete.csv"),
        "clients",
        clock=lambda: START + timedelta(minutes=1),
    )
    run_job(database, clock=lambda: START + timedelta(minutes=1))
    assert list_records(database, "clients") == []


def test_list_intake_filters_by_status(database, output_dir, tmp_path):
    """List the whole intake queue or only one status."""
    _load(database, output_dir, tmp_path)
    valid = list_intake(database, "valid")
    pending = list_intake(database, "pending")
    assert len(valid) == 2
    assert pending == []
    assert len(list_intake(database)) == 2


def test_list_runs_returns_each_execution(database, output_dir, tmp_path):
    """List each stage recorded in the run log."""
    _load(database, output_dir, tmp_path)
    stages = [row["stage"] for row in list_runs(database)]
    assert stages == ["ingestion", "ingestion", "validation", "transformation", "load", "load"]


def test_list_daily_operations_returns_the_detail_rows(database, output_dir, tmp_path):
    """List the consolidated detail rows for the day."""
    _load(database, output_dir, tmp_path)
    codes = [row["code"] for row in list_daily_operations(database)]
    assert codes == ["COL-1"]
