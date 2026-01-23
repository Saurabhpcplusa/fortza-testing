
ALTER TABLE fraud_detection.salesforce_users
ADD CONSTRAINT unique_org_id UNIQUE (org_id);
CREATE TABLE fraud_detection.salesforce_builds (
    org_id VARCHAR(255),
    build_id INT,
    PRIMARY KEY (org_id, build_id),
    FOREIGN KEY (org_id) REFERENCES fraud_detection.salesforce_users(org_id) ON DELETE CASCADE ON UPDATE CASCADE,
    FOREIGN KEY (build_id) REFERENCES fraud_detection.builds(id) ON DELETE CASCADE ON UPDATE CASCADE
);
ALTER TABLE fraud_detection.Builds
ALTER COLUMN app_user_id DROP NOT NULL;

ALTER TABLE fraud_detection.salesforce_builds
DROP CONSTRAINT salesforce_builds_pkey;

ALTER TABLE fraud_detection.salesforce_builds
ADD COLUMN id SERIAL PRIMARY KEY;