_UPSERT = """
INSERT INTO source_checkpoint (
    source_name,
    last_point,
    interval_start,
    interval_end,
    batch_id,
    status,
    quantity,
    updated_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(source_name) DO UPDATE SET
    last_point = excluded.last_point,
    interval_start = excluded.interval_start,
    interval_end = excluded.interval_end,
    batch_id = excluded.batch_id,
    status = excluded.status,
    quantity = excluded.quantity,
    updated_at = excluded.updated_at
"""


class SourceCheckpointRepository:
    def __init__(self, manager):
        self._manager = manager

    def get(self, source_name):
        rows = self._manager.query(
            "SELECT * FROM source_checkpoint WHERE source_name = ?",
            [source_name],
        )
        if not rows:
            return None
        return dict(rows[0])

    def upsert(self, checkpoint):
        self._manager.execute(
            _UPSERT,
            [
                checkpoint["source_name"],
                checkpoint["last_point"],
                checkpoint["interval_start"],
                checkpoint["interval_end"],
                checkpoint["batch_id"],
                checkpoint["status"],
                checkpoint["quantity"],
                checkpoint["updated_at"],
            ],
        )

    def list_all(self):
        return self._manager.query(
            "SELECT * FROM source_checkpoint ORDER BY source_name"
        )
