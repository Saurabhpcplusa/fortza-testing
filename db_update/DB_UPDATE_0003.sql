ALTER TABLE fraud_detection.salesforce_users
ADD COLUMN client_id VARCHAR(255),
ADD COLUMN client_secret VARCHAR(255),
ADD COLUMN org_url VARCHAR(255);
