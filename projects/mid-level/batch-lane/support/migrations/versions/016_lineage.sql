CREATE TABLE IF NOT EXISTS lineage (
    target_table TEXT NOT NULL,
    code TEXT NOT NULL,
    source_name TEXT NOT NULL DEFAULT '',
    source_file TEXT NOT NULL,
    source_format TEXT NOT NULL,
    stages TEXT NOT NULL,
    destination TEXT NOT NULL,
    execution_version TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    PRIMARY KEY (target_table, code)
);

CREATE INDEX IF NOT EXISTS idx_lineage_execution_version ON lineage (execution_version);
