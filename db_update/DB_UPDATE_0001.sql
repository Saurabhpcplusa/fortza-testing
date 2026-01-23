CREATE TABLE fraud_detection.salesforce_users (
    id SERIAL PRIMARY KEY,
    org_id VARCHAR(255) NOT NULL,
    token VARCHAR(255) NOT NULL
);