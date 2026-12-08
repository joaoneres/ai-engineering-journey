"""Tests sync, which processes pending rows before their wait elapses."""

from datetime import datetime, timedelta, timezone

from application.use_cases.attach_file import attach_file
from application.use_cases.run_job import run_job
from application.use_cases.run_job import run_sync

START = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)


def test_sync_runs_every_pending_row_before_its_wait_elapses(database, rows, counts, tmp_path):
    """Sync reads pending rows that are still inside their wait."""
    (tmp_path / "collections.csv").write_text(
        "collection_code,client_code,region,owner,status,expected_deadline,actual_deadline,operation_date\n"
        "COL-1,CL-1,North,Marina Costa,collected,2026-12-01,2026-12-01,2026-12-01\n"
    )
    (tmp_path / "clients.csv").write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
    )
    attach_file(database, str(tmp_path / "collections.csv"), "collections", clock=lambda: START)
    run_job(database, clock=lambda: START)
    waiting = run_job(database, clock=lambda: START + timedelta(minutes=1))
    assert waiting["rows_read"] == 0
    attach_file(database, str(tmp_path / "clients.csv"), "clients", clock=lambda: START)
    result = run_sync(database, clock=lambda: START + timedelta(minutes=1))
    assert result["rows_read"] == 2
    assert result["rows_written"] == 2
    assert result["rows_rejected"] == 0
    log = rows("SELECT stage FROM run_log ORDER BY id DESC")[0]
    assert log["stage"] == "sync"
    assert counts()["collections"] == 1
