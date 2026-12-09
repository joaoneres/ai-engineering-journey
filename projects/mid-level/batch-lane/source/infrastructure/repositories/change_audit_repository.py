_INSERT = """
INSERT INTO change_audit (
    target_table,
    code,
    field,
    before_value,
    after_value,
    change,
    source_name,
    source_file,
    execution_version,
    recorded_at
) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
"""


class ChangeAuditRepository:
    def __init__(self, manager):
        self._manager = manager

    def append(self, row):
        self._manager.execute(
            _INSERT,
            [
                row["target_table"],
                row["code"],
                row["field"],
                row["before_value"],
                row["after_value"],
                row["change"],
                row.get("source_name") or "",
                row["source_file"],
                row["execution_version"],
                row["recorded_at"],
            ],
        )

    def list_all(self):
        return self._manager.query(
            "SELECT * FROM change_audit ORDER BY id"
        )

    def list_for(self, target_table, code):
        return self._manager.query(
            "SELECT * FROM change_audit WHERE target_table = ? AND code = ? "
            "ORDER BY id",
            [target_table, code],
        )
