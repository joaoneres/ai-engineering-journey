_UPSERT = """
INSERT INTO lineage (
    target_table,
    code,
    source_name,
    source_file,
    source_format,
    stages,
    destination,
    execution_version,
    updated_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
ON CONFLICT(target_table, code) DO UPDATE SET
    source_name = excluded.source_name,
    source_file = excluded.source_file,
    source_format = excluded.source_format,
    stages = excluded.stages,
    destination = excluded.destination,
    execution_version = excluded.execution_version,
    updated_at = excluded.updated_at
"""


class LineageRepository:
    def __init__(self, manager):
        self._manager = manager

    def upsert(self, row):
        self._manager.execute(
            _UPSERT,
            [
                row["target_table"],
                row["code"],
                row.get("source_name") or "",
                row["source_file"],
                row["source_format"],
                row["stages"],
                row["destination"],
                row["execution_version"],
                row["updated_at"],
            ],
        )

    def get(self, target_table, code):
        rows = self._manager.query(
            "SELECT * FROM lineage WHERE target_table = ? AND code = ?",
            [target_table, code],
        )
        if not rows:
            return None
        return rows[0]

    def list_all(self):
        return self._manager.query(
            "SELECT * FROM lineage ORDER BY target_table, code"
        )
