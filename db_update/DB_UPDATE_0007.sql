-- Rename table if it exists
ALTER TABLE fraud_detection.error_logs
RENAME TO logs;

-- Rename columns (will error if column doesn't exist, so run only once per env)
ALTER TABLE fraud_detection.logs
RENAME COLUMN error_message TO log_message;

ALTER TABLE fraud_detection.logs
RENAME COLUMN error_stack TO log_details;

-- Add column if it doesn't exist
ALTER TABLE fraud_detection.logs
ADD COLUMN log_type TEXT DEFAULT 'error';

-- Create db_versions table if it doesn't exist
CREATE TABLE IF NOT EXISTS fraud_detection.db_versions (
    db_version_id SERIAL PRIMARY KEY,
    db_version_number INTEGER NOT NULL UNIQUE,
    applied_at TIMESTAMPTZ DEFAULT NOW()
);

-- Insert version record
INSERT INTO fraud_detection.db_versions (db_version_number)
VALUES (7)
ON CONFLICT (db_version_number) DO NOTHING;
