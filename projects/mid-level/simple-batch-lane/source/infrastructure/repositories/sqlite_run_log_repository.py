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
    duration_ms
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class SqliteRunLogRepository:
    def __init__(self, manager):
        self._manager = manager

    def list_all(self):
        return self._manager.query("SELECT * FROM run_log ORDER BY id")

    def insert(self, rows_read, rows_written, rows_rejected, started_at, finished_at, execution_version, stage, status, detail, duration_ms):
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
            ],
        )
