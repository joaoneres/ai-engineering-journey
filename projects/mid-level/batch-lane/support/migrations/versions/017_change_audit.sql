CREATE TABLE IF NOT EXISTS change_audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    target_table TEXT NOT NULL,
    code TEXT NOT NULL,
    field TEXT NOT NULL,
    before_value TEXT NOT NULL DEFAULT '',
    after_value TEXT NOT NULL DEFAULT '',
    change TEXT NOT NULL,
    source_name TEXT NOT NULL DEFAULT '',
    source_file TEXT NOT NULL,
    execution_version TEXT NOT NULL,
    recorded_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_change_audit_key ON change_audit (target_table, code);
CREATE INDEX IF NOT EXISTS idx_change_audit_execution_version ON change_audit (execution_version);
