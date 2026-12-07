CREATE TABLE IF NOT EXISTS deliveries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    delivery_id TEXT NOT NULL UNIQUE,
    collection_id INTEGER NOT NULL REFERENCES collections (id),
    client_id INTEGER NOT NULL REFERENCES clients (id),
    region TEXT NOT NULL,
    unit TEXT NOT NULL,
    channel TEXT NOT NULL,
    delivered_at TEXT,
    original_deadline TEXT NOT NULL,
    final_status TEXT NOT NULL,
    late INTEGER NOT NULL CHECK (late IN (0, 1)),
    success INTEGER NOT NULL CHECK (success IN (0, 1))
);

CREATE INDEX IF NOT EXISTS idx_deliveries_collection_id ON deliveries (collection_id);
CREATE INDEX IF NOT EXISTS idx_deliveries_client_id ON deliveries (client_id);
CREATE INDEX IF NOT EXISTS idx_deliveries_final_status ON deliveries (final_status);
CREATE INDEX IF NOT EXISTS idx_deliveries_delivered_at ON deliveries (delivered_at);
