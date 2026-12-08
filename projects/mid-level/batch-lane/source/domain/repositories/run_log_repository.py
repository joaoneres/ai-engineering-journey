from typing import Protocol


class RunLogRepository(Protocol):
    def insert(self, rows_read, rows_written, rows_rejected, started_at, finished_at, execution_version, stage, status, detail, duration_ms, rows_inserted, rows_updated, rows_deduplicated, rows_delayed):
        ...

    def list_all(self):
        ...
