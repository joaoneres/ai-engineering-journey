CREATE TABLE IF NOT EXISTS source_checkpoint (
    source_name TEXT PRIMARY KEY,
    last_point TEXT,
    interval_start TEXT NOT NULL,
    interval_end TEXT NOT NULL,
    batch_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('succeeded', 'failed')),
    quantity INTEGER NOT NULL,
    updated_at TEXT NOT NULL
);
