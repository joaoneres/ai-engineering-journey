"""Tests the pipeline: the queue pass, then the consolidated output."""

from datetime import datetime, timezone
from pathlib import Path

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


def test_a_failed_queue_pass_does_not_consolidate(database, rows, output_dir):
    """A failed queue pass does not call consolidation."""
    calls = []

    def fail_queue(*args, **kwargs):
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
