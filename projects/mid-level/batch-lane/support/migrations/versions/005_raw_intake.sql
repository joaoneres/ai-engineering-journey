CREATE TABLE IF NOT EXISTS raw_intake (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file TEXT NOT NULL,
    source_format TEXT NOT NULL CHECK (source_format IN ('csv', 'json', 'parquet')),
    raw_payload TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'valid', 'rejected')),
    rejection_reason TEXT,
    processed_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_raw_intake_status ON raw_intake (status);
CREATE INDEX IF NOT EXISTS idx_raw_intake_source_file ON raw_intake (source_file);
