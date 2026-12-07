CREATE TABLE IF NOT EXISTS occurrences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    occurrence_id TEXT NOT NULL UNIQUE,
    collection_id INTEGER NOT NULL REFERENCES collections (id),
    delivery_id INTEGER REFERENCES deliveries (id),
    type TEXT NOT NULL,
    description TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    owner TEXT NOT NULL,
    severity TEXT NOT NULL,
    resolution_status TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_occurrences_collection_id ON occurrences (collection_id);
CREATE INDEX IF NOT EXISTS idx_occurrences_delivery_id ON occurrences (delivery_id);
CREATE INDEX IF NOT EXISTS idx_occurrences_resolution_status ON occurrences (resolution_status);
