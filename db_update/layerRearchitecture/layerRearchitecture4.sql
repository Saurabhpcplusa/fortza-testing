BEGIN;

INSERT INTO fraud_detection.PlanLayerJoin (PlanId, LayerId)
VALUES (
    (SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'),
    (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Identity Signal layer')
);

INSERT INTO fraud_detection.AddOns (AddOnName, Price)
VALUES ('Identity Signal', 200);

INSERT INTO fraud_detection.AddOnLayerJoin (AddOnId, LayerId)
VALUES (
    (SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Identity Signal'),
    (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Identity Signal layer')
);

REFRESH MATERIALIZED VIEW fraud_detection.user_subscription_view;

COMMIT;