"""Tests the pipeline: the queue pass, then the consolidated output."""

import json
from datetime import datetime, timezone
from pathlib import Path

from application.use_cases.alerts import STAGE_ATTEMPTS
from application.use_cases.attach_file import attach_file
from application.use_cases.run_pipeline import run_pipeline

START = datetime(2026, 12, 7, 21, 0, tzinfo=timezone.utc)


def test_pipeline_runs_the_queue_pass_and_then_consolidates(database, rows, output_dir, tmp_path):
    """The queue pass continues into consolidation under the same version."""
    source = tmp_path / "clients.csv"
    source.write_text(
        "client_code,name,segment,city,state,region,active\n"
        "CL-1,North Market,retail,Manaus,AM,North,true\n"
        "CL-2,South Market,retail,Recife,PE,South,maybe\n"
    )
    attach_file(database, str(source), "clients", clock=lambda: START)
    result = run_pipeline(database, str(output_dir), clock=lambda: START)
    assert not result["stopped"]
    assert [stage["stage"] for stage in result["stages"]] == [
        "validation",
        "transformation",
        "load",
        "load",
        "audit",
    ]
    assert result["stages"][0]["rows_written"] == 1
    assert result["stages"][0]["rows_rejected"] == 1
    assert result["stages"][3]["rows_read"] == 1
    assert result["stages"][3]["rows_written"] == 0
    logs = rows(
        "SELECT stage, status, execution_version, rows_rejected, duration_ms FROM run_log ORDER BY id"
    )
    assert [row["stage"] for row in logs] == [
        "ingestion",
        "validation",
        "transformation",
        "load",
        "load",
        "audit",
    ]
    assert all(row["status"] == "succeeded" for row in logs)
    assert all(row["execution_version"] == result["execution_version"] for row in logs)
    assert all(row["duration_ms"] >= 0 for row in logs)
    rejected = rows("SELECT status, rejection_reason FROM raw_intake WHERE status = 'rejected'")
    assert len(rejected) == 1
    assert not Path(output_dir).exists()


def test_a_failed_queue_pass_retries_then_does_not_consolidate(database, rows, output_dir, capsys):
    """A failed queue pass retries, then does not call consolidation."""
    calls = []
    attempts = []

    def fail_queue(*args, **kwargs):
        attempts.append(1)
        raise RuntimeError("disk full")

    def consolidate(*args, **kwargs):
        calls.append("consolidated")

    result = run_pipeline(
        database,
        str(output_dir),
        clock=lambda: START,
        queue_pass=fail_queue,
        consolidate=consolidate,
    )
    assert result["stopped"]
    assert calls == []
    assert len(attempts) == STAGE_ATTEMPTS
    alerts = [json.loads(line) for line in capsys.readouterr().err.splitlines() if '"alert"' in line]
    assert [row["alert"] for row in alerts] == ["failed"] * STAGE_ATTEMPTS
    assert [stage["stage"] for stage in result["stages"]] == ["queue_pass", "audit"]
    assert result["stages"][0]["status"] == "failed"
    assert result["stages"][0]["detail"] == "disk full"
    log = rows("SELECT stage, status, detail FROM run_log")
    assert log == [
        {
            "stage": "queue_pass",
            "status": "failed",
            "detail": "disk full",
        },
        {
            "stage": "audit",
            "status": "failed",
            "detail": "disk full",
        },
    ]


def test_a_stage_retries_and_then_succeeds(database, output_dir):
    """A stage that fails once is retried and the pipeline continues."""
    attempts = []

    def flaky_queue(*args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise RuntimeError("lock")
        return {
            "started_at": "2026-12-07T21:00:00.000000Z",
            "finished_at": "2026-12-07T21:00:00.000000Z",
            "rows_read": 0,
            "rows_written": 0,
            "rows_rejected": 0,
        }

    def consolidate(*args, **kwargs):
        return {
            "started_at": "2026-12-07T21:00:00.000000Z",
            "finished_at": "2026-12-07T21:00:00.000000Z",
            "rows_read": 0,
            "rows_written": 0,
            "rows_rejected": 0,
        }

    result = run_pipeline(
        database,
        str(output_dir),
        clock=lambda: START,
        queue_pass=flaky_queue,
        consolidate=consolidate,
    )
    assert not result["stopped"]
    assert len(attempts) == 2


def test_rejected_majority_emits_a_volume_alert(database, output_dir, capsys):
    """More than half rejected rows emit a volume alert and the run continues."""
    def reject_most(*args, **kwargs):
        return {
            "started_at": "2026-12-07T21:00:00.000000Z",
            "finished_at": "2026-12-07T21:00:00.000000Z",
            "rows_read": 10,
            "rows_written": 2,
            "rows_rejected": 8,
            "rows_delayed": 0,
        }

    def consolidate(*args, **kwargs):
        return {
            "started_at": "2026-12-07T21:00:00.000000Z",
            "finished_at": "2026-12-07T21:00:00.000000Z",
            "rows_read": 2,
            "rows_written": 0,
            "rows_rejected": 0,
        }

    result = run_pipeline(
        database,
        str(output_dir),
        clock=lambda: START,
        queue_pass=reject_most,
        consolidate=consolidate,
    )
    assert not result["stopped"]
    alerts = [json.loads(line) for line in capsys.readouterr().err.splitlines() if '"alert": "volume"' in line]
    assert alerts[0]["stage"] == "queue_pass"
    assert alerts[0]["rows_rejected"] == 8
