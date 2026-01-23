DROP TABLE IF EXISTS fraud_detection.org_connections;

CREATE TABLE fraud_detection.org_connections (
    org_id VARCHAR(32) NOT NULL,
    app_user_id INT,
    cert_ui_name VARCHAR(255),
    cert_updated_at TIMESTAMPTZ,
    cert_public_key_pem TEXT
);

ALTER TABLE fraud_detection.org_connections
ADD CONSTRAINT org_connections_pk PRIMARY KEY (org_id);

ALTER TABLE fraud_detection.org_connections
ADD CONSTRAINT fk_app_user
FOREIGN KEY (app_user_id)
REFERENCES fraud_detection.app_users(id);

ALTER TABLE fraud_detection.salesforce_builds
DROP CONSTRAINT salesforce_builds_org_id_fkey;

-- Insert version record
INSERT INTO fraud_detection.db_versions (db_version_number)
VALUES (9)
ON CONFLICT (db_version_number) DO NOTHING;