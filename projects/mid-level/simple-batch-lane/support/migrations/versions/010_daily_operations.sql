CREATE TABLE IF NOT EXISTS daily_operations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_type TEXT NOT NULL,
    code TEXT NOT NULL,
    collection_code TEXT NOT NULL,
    client_code TEXT NOT NULL,
    client_name TEXT NOT NULL,
    unit_code TEXT NOT NULL,
    region TEXT NOT NULL,
    status TEXT NOT NULL,
    operation_date TEXT NOT NULL,
    execution_version TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_daily_operations_operation_date
    ON daily_operations (operation_date);
