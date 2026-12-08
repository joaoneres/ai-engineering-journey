from domain.clock import duration_ms
from domain.enums import RunStatus
from infrastructure.unit_of_work.sqlite_unit_of_work import SqliteUnitOfWork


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


def record_stage(database_path, stage, status, version, started_at, finished_at, rows_read, rows_written, rows_rejected, detail=None):
    with SqliteUnitOfWork(database_path) as unit_of_work:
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
