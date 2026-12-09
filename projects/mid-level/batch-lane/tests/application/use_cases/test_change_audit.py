"""Tests that an update keeps origin, version, and the previous field value."""

from datetime import datetime, timedelta, timezone

from application.use_cases.attach_file import attach_file
from application.use_cases.run_job import run_job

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


def test_an_insert_does_not_write_change_audit(database, rows, tmp_path):
    """The first load has no previous value, so the history stays empty."""
    _load(database, tmp_path)
    assert rows("SELECT id FROM change_audit") == []


def test_an_owner_update_records_the_previous_value(database, rows, tmp_path):
    """A later payload stores the old owner, the new owner, origin, and execution."""
    _load(database, tmp_path)
    (tmp_path / "update.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Other Desk,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    attach_file(
        database,
        str(tmp_path / "update.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    result = run_job(database, clock=lambda: START + timedelta(minutes=2))
    found = rows(
        "SELECT field, before_value, after_value, change, source_name, execution_version "
        "FROM change_audit WHERE target_table = 'collections' AND code = 'COL-1'"
    )
    owner = [row for row in found if row["field"] == "owner"][0]
    assert owner["before_value"] == "Marina Costa"
    assert owner["after_value"] == "Other Desk"
    assert owner["change"] == "update"
    assert owner["source_name"] == ""
    assert owner["execution_version"] == result["execution_version"]


def test_a_logical_delete_records_the_deleted_flag(database, rows, tmp_path):
    """A delete change stores deleted going from 0 to 1."""
    _load(database, tmp_path)
    (tmp_path / "delete.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date,change\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01,delete\n"
    )
    attach_file(
        database,
        str(tmp_path / "delete.csv"),
        "collections",
        clock=lambda: START + timedelta(minutes=1),
    )
    run_job(database, clock=lambda: START + timedelta(minutes=2))
    found = rows(
        "SELECT field, before_value, after_value, change "
        "FROM change_audit WHERE code = 'COL-1' AND field = 'deleted'"
    )[0]
    assert found["before_value"] == "0"
    assert found["after_value"] == "1"
    assert found["change"] == "delete"
