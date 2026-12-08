_INSERT = """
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
    duration_ms,
    rows_inserted,
    rows_updated,
    rows_deduplicated,
    rows_delayed
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class RunLogRepository:
    def __init__(self, manager):
        self._manager = manager

    def list_all(self):
        return self._manager.query("SELECT * FROM run_log ORDER BY id")

    def insert(self, rows_read, rows_written, rows_rejected, started_at, finished_at, execution_version, stage, status, detail, duration_ms, rows_inserted, rows_updated, rows_deduplicated, rows_delayed):
        self._manager.execute(
            _INSERT,
            [
                rows_read,
                rows_written,
                rows_rejected,
                started_at,
                finished_at,
                execution_version,
                stage,
                status,
                detail,
                duration_ms,
                rows_inserted,
                rows_updated,
                rows_deduplicated,
                rows_delayed,
            ],
        )
