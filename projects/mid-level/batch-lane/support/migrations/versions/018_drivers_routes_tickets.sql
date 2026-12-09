CREATE TABLE IF NOT EXISTS drivers (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    driver_code TEXT NOT NULL UNIQUE,
    region TEXT NOT NULL,
    deleted INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_drivers_region ON drivers (region);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_code TEXT NOT NULL UNIQUE,
    client_id INTEGER NOT NULL REFERENCES clients (id),
    region TEXT NOT NULL,
    deleted INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_tickets_client_id ON tickets (client_id);
CREATE INDEX IF NOT EXISTS idx_tickets_region ON tickets (region);

CREATE TABLE IF NOT EXISTS routes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    route_code TEXT NOT NULL UNIQUE,
    region TEXT NOT NULL,
    unit TEXT NOT NULL,
    unit_id INTEGER NOT NULL REFERENCES units (id),
    driver_code TEXT,
    driver_id INTEGER REFERENCES drivers (id),
    deleted INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_routes_unit_id ON routes (unit_id);
CREATE INDEX IF NOT EXISTS idx_routes_driver_id ON routes (driver_id);
CREATE INDEX IF NOT EXISTS idx_routes_region ON routes (region);
