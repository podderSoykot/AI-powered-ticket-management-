-- Run once if `buses` already exists without registration columns (Postgres).
ALTER TABLE buses ADD COLUMN IF NOT EXISTS bus_number VARCHAR(64) NOT NULL DEFAULT '';
ALTER TABLE buses ADD COLUMN IF NOT EXISTS license_number VARCHAR(64) NOT NULL DEFAULT '';
