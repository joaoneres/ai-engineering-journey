import json
import sys

from domain.services.clock import duration_ms
from domain.enums import RunStatus
from application.runtime import open_unit_of_work


def emit_stage(stage, status, version, started_at, finished_at, rows_read, rows_written, rows_rejected, detail=None):
    """Write one JSON line for the stage. A failure still emits the line."""
    payload = {
        "detail": detail,
        "duration_ms": duration_ms(started_at, finished_at),
        "execution_version": version,
        "finished_at": finished_at,
        "rows_read": rows_read,
        "rows_rejected": rows_rejected,
        "rows_written": rows_written,
        "stage": stage.value,
        "started_at": started_at,
        "status": status.value,
    }
    sys.stderr.write(json.dumps(payload, sort_keys=True) + "\n")


def insert_stage(run_log, stage, status, version, started_at, finished_at, rows_read, rows_written, rows_rejected, detail=None):
    run_log.insert(
        rows_read,
        rows_written,
        rows_rejected,
        started_at,
        finished_at,
        version,
        stage.value,
        status.value,
        detail,
        duration_ms(started_at, finished_at),
    )
    emit_stage(
        stage,
        status,
        version,
        started_at,
        finished_at,
        rows_read,
        rows_written,
        rows_rejected,
        detail,
    )


def record_stage(database_path, stage, status, version, started_at, finished_at, rows_read, rows_written, rows_rejected, detail=None):
    with open_unit_of_work(database_path) as unit_of_work:
        insert_stage(
            unit_of_work.run_log,
            stage,
            status,
            version,
            started_at,
            finished_at,
            rows_read,
            rows_written,
            rows_rejected,
            detail,
        )
        unit_of_work.commit()


SUCCEEDED = RunStatus.SUCCEEDED
FAILED = RunStatus.FAILED
