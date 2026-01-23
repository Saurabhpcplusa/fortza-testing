INSERT INTO fraud_detection.fortza_layers 
(layer_name, is_fatal, layer_key, layer_value, sort_order, details)
VALUES
(
    'IP Address layer',
    B'0',
    'IP Address',
    'ip_address',
    13,
    'The IP Address layer evaluates the risk of an IP address for fraud detection. It checks if the IP is safe, potentially fraudulent, or using VPN/proxy.'
);

INSERT INTO fraud_detection.AddOns (AddOnName, Price) VALUES
('IP Address', 200);

INSERT INTO fraud_detection.AddOnLayerJoin (AddOnId, LayerId) VALUES
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'IP Address'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'IP Address layer'));

INSERT INTO fraud_detection.PlanLayerJoin (PlanId, LayerId)
VALUES (
    (SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'),
    (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'IP Address layer')
);

REFRESH MATERIALIZED VIEW fraud_detection.user_subscription_view;

INSERT INTO fraud_detection.db_versions (db_version_number)
VALUES (8)
ON CONFLICT (db_version_number) DO NOTHING;