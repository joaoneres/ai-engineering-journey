"""Tests that a loaded record keeps origin, stages, destination, and execution."""

from datetime import datetime, timedelta, timezone

from application.use_cases.attach_file import attach_file
from application.use_cases.build_consolidated import build_consolidated
from application.use_cases.run_job import run_job
from domain.services.lineage import CONSOLIDATED_STAGES
from domain.services.lineage import LOAD_STAGES

START = datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)


def _load(database, folder):
    (folder / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    (folder / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(database, str(folder / "clients.csv"), "clients", clock=lambda: START)
    attach_file(database, str(folder / "collections.csv"), "collections", clock=lambda: START)
    return run_job(database, clock=lambda: START)


def test_a_loaded_row_records_origin_and_operational_destination(database, rows, tmp_path):
    """A valid collection stores origin, load stages, and the operational table."""
    result = _load(database, tmp_path)
    found = rows(
        "SELECT source_file, source_name, stages, destination, execution_version "
        "FROM lineage WHERE target_table = 'collections' AND code = 'COL-1'"
    )[0]
    assert "collections.csv" in found["source_file"]
    assert found["source_name"] == ""
    assert found["stages"] == LOAD_STAGES
    assert found["destination"] == "collections"
    assert found["execution_version"] == result["execution_version"]


def test_consolidation_adds_the_date_folder_to_lineage(database, rows, output_dir, tmp_path):
    """Consolidation appends the daily and processed destinations for that date."""
    _load(database, tmp_path)
    later = build_consolidated(
        database,
        str(output_dir),
        clock=lambda: START + timedelta(minutes=1),
    )
    found = rows(
        "SELECT stages, destination, execution_version "
        "FROM lineage WHERE target_table = 'collections' AND code = 'COL-1'"
    )[0]
    assert found["stages"] == CONSOLIDATED_STAGES
    assert "daily_operations/2026-12-01" in found["destination"]
    assert "processed/date=2026-12-01" in found["destination"]
    assert found["execution_version"] == later["execution_version"]
