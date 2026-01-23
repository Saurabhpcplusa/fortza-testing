-- the schema name is fraud_detection
BEGIN;

-- DROP TABLE IF EXISTS fraud_detection.subscription CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.plan_types CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.plan_features CASCADE;

CREATE TABLE fraud_detection.Plans (
    PlanId SERIAL PRIMARY KEY,
    PlanName TEXT NOT NULL,
    Price NUMERIC(10, 2) NOT NULL,
    AllowedTransactions INTEGER NOT NULL
);

CREATE TABLE fraud_detection.Subscriptions (
    SubscriptionId SERIAL PRIMARY KEY,
    UserId INTEGER NOT NULL,
    PlanId INTEGER NOT NULL,
    StartDate DATE NOT NULL,
    EndDate DATE,
    IsActive BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (UserId) REFERENCES fraud_detection.app_users(id),
    FOREIGN KEY (PlanId) REFERENCES fraud_detection.Plans(PlanId)
);

CREATE TABLE fraud_detection.AddOns (
    AddOnId SERIAL PRIMARY KEY,
    AddOnName TEXT NOT NULL,
    Price NUMERIC(10, 2) NOT NULL
);

CREATE TABLE fraud_detection.SubscriptionAddOnJoin (
    SubscriptionAddOnJoinId SERIAL PRIMARY KEY,
    SubscriptionId INTEGER NOT NULL,
    AddOnId INTEGER NOT NULL,
    FOREIGN KEY (SubscriptionId) REFERENCES fraud_detection.Subscriptions(SubscriptionId),
    FOREIGN KEY (AddOnId) REFERENCES fraud_detection.AddOns(AddOnId)
);

CREATE TABLE fraud_detection.AddOnLayerJoin (
    AddOnLayerJoinId SERIAL PRIMARY KEY,
    AddOnId INTEGER NOT NULL,
    LayerId INTEGER NOT NULL,
    FOREIGN KEY (AddOnId) REFERENCES fraud_detection.AddOns(AddOnId),
    FOREIGN KEY (LayerId) REFERENCES fraud_detection.fortza_layers(id)
);

CREATE TABLE fraud_detection.PlanLayerJoin (
    PlanLayerJoinId SERIAL PRIMARY KEY,
    PlanId INTEGER NOT NULL,
    LayerId INTEGER NOT NULL,
    FOREIGN KEY (PlanId) REFERENCES fraud_detection.Plans(PlanId),
    FOREIGN KEY (LayerId) REFERENCES fraud_detection.fortza_layers(id)
);

COMMIT;


-- Anti 

-- DROP TABLE IF EXISTS fraud_detection.PlanLayerJoin CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.AddOnLayerJoin CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.SubscriptionAddOnJoin CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.Subscriptions CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.AddOns CASCADE;
-- DROP TABLE IF EXISTS fraud_detection.Plans CASCADE;
-- Anti