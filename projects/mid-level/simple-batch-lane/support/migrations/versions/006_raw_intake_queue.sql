ALTER TABLE raw_intake ADD COLUMN target_table TEXT NOT NULL DEFAULT '';

ALTER TABLE raw_intake ADD COLUMN attempt_count INTEGER NOT NULL DEFAULT 0;

ALTER TABLE raw_intake ADD COLUMN next_eligible_at TEXT;
