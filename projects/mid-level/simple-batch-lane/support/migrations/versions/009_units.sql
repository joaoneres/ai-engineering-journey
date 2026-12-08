CREATE TABLE IF NOT EXISTS units (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    unit_code TEXT NOT NULL UNIQUE,
    region TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_units_region ON units (region);

ALTER TABLE deliveries ADD COLUMN unit_id INTEGER REFERENCES units (id);

CREATE INDEX IF NOT EXISTS idx_deliveries_unit_id ON deliveries (unit_id);

INSERT INTO units (unit_code, region)
SELECT DISTINCT unit, region
FROM deliveries
WHERE unit NOT IN (SELECT unit_code FROM units);

UPDATE deliveries
SET unit_id = (SELECT id FROM units WHERE units.unit_code = deliveries.unit)
WHERE unit_id IS NULL;
