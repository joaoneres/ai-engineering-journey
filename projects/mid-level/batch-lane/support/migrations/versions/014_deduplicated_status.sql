CREATE TABLE raw_intake_new (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    source_file TEXT NOT NULL,
    source_format TEXT NOT NULL CHECK (source_format IN ('csv', 'json', 'parquet')),
    raw_payload TEXT NOT NULL,
    ingested_at TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('pending', 'valid', 'rejected', 'deduplicated')),
    rejection_reason TEXT,
    processed_at TEXT,
    target_table TEXT NOT NULL DEFAULT '',
    attempt_count INTEGER NOT NULL DEFAULT 0,
    next_eligible_at TEXT,
    late_arrival INTEGER NOT NULL DEFAULT 0
);

INSERT INTO raw_intake_new (
    id,
    source_file,
    source_format,
    raw_payload,
    ingested_at,
    status,
    rejection_reason,
    processed_at,
    target_table,
    attempt_count,
    next_eligible_at,
    late_arrival
)
SELECT
    id,
    source_file,
    source_format,
    raw_payload,
    ingested_at,
    status,
    rejection_reason,
    processed_at,
    target_table,
    attempt_count,
    next_eligible_at,
    late_arrival
FROM raw_intake;

DROP TABLE raw_intake;

ALTER TABLE raw_intake_new RENAME TO raw_intake;

CREATE INDEX IF NOT EXISTS idx_raw_intake_status ON raw_intake (status);

CREATE INDEX IF NOT EXISTS idx_raw_intake_source_file ON raw_intake (source_file);

ALTER TABLE raw_intake ADD COLUMN source_name TEXT NOT NULL DEFAULT '';
