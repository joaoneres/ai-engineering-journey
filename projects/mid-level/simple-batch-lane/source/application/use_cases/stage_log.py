from domain.clock import duration_ms
from domain.enums import RunStatus
from infrastructure.databases.sqlite import ConnectionManager

INSERT_STAGE = """
INSERT INTO run_log (
    rows_read,
    rows_written,
    rows_rejected,
    started_at,
    finished_at,
    execution_version,
    stage,
    status,
    detail,
    duration_ms
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


def insert_stage(manager, stage, status, version, started_at, finished_at, rows_read, rows_written, rows_rejected, detail=None):
    manager.execute(
        INSERT_STAGE,
        [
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
        ],
    )


def record_stage(database_path, stage, status, version, started_at, finished_at, rows_read, rows_written, rows_rejected, detail=None):
    manager = ConnectionManager(database_path)
    try:
        manager.initialize()
        insert_stage(
            manager,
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
        manager.commit()
    finally:
        manager.close()


SUCCEEDED = RunStatus.SUCCEEDED
FAILED = RunStatus.FAILED
