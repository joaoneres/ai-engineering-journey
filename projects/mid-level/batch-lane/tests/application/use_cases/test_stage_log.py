"""Tests writing one stage into the run log."""

import json
from datetime import datetime, timedelta, timezone

from application.use_cases.stage_log import FAILED
from application.use_cases.stage_log import SUCCEEDED
from application.use_cases.stage_log import record_stage
from domain.enums import Stage
from domain.services.clock import format_utc


def test_record_stage_writes_the_run(database, rows):
    """A succeeded stage stores the counts and the duration."""
    started = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    finished = started + timedelta(seconds=2)
    record_stage(
        database,
        Stage.QUEUE_PASS,
        SUCCEEDED,
        format_utc(started),
        format_utc(started),
        format_utc(finished),
        3,
        2,
        1,
    )
    found = rows(
        "SELECT stage, status, rows_read, rows_written, rows_inserted, rows_updated, "
        "rows_rejected, rows_deduplicated, rows_delayed, duration_ms FROM run_log"
    )
    assert found == [{
        "stage": "queue_pass",
        "status": "succeeded",
        "rows_read": 3,
        "rows_written": 2,
        "rows_inserted": 2,
        "rows_updated": 0,
        "rows_rejected": 1,
        "rows_deduplicated": 0,
        "rows_delayed": 0,
        "duration_ms": 2000,
    }]


def test_record_stage_writes_a_json_line(database, capsys):
    """A stage writes one JSON line, including a failure."""
    started = datetime(2026, 12, 7, 15, 0, tzinfo=timezone.utc)
    finished = started + timedelta(seconds=2)
    record_stage(
        database,
        Stage.VALIDATION,
        FAILED,
        format_utc(started),
        format_utc(started),
        format_utc(finished),
        3,
        0,
        1,
        "disk full",
    )
    line = capsys.readouterr().err.strip().splitlines()[-1]
    payload = json.loads(line)
    assert payload["stage"] == "validation"
    assert payload["status"] == "failed"
    assert payload["detail"] == "disk full"
    assert payload["rows_read"] == 3
    assert payload["rows_rejected"] == 1
    assert payload["rows_inserted"] == 0
    assert payload["rows_updated"] == 0
    assert payload["rows_deduplicated"] == 0
    assert payload["rows_delayed"] == 0
