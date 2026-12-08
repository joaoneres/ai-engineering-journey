CREATE TABLE IF NOT EXISTS collections (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    collection_code TEXT NOT NULL UNIQUE,
    client_id INTEGER NOT NULL REFERENCES clients (id),
    region TEXT NOT NULL,
    owner TEXT NOT NULL,
    status TEXT NOT NULL,
    expected_deadline TEXT NOT NULL,
    actual_deadline TEXT,
    operation_date TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_collections_client_id ON collections (client_id);
CREATE INDEX IF NOT EXISTS idx_collections_operation_date ON collections (operation_date);
CREATE INDEX IF NOT EXISTS idx_collections_status ON collections (status);
CREATE INDEX IF NOT EXISTS idx_collections_region ON collections (region);
