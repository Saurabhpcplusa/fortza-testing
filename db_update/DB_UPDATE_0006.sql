CREATE TABLE fraud_detection.error_logs (
    id SERIAL PRIMARY KEY,
    error_message TEXT,
    error_stack TEXT,
    api_name TEXT,
    user_id INTEGER,
    created_at TIMESTAMPTZ DEFAULT CURRENT_TIMESTAMP
);