BEGIN;

INSERT INTO fraud_detection.Plans (PlanName, Price, AllowedTransactions) VALUES
('Starter Lite', 500, 1000),
('Starter', 1000, 3000),
('Growth', 1400, 6000),
('Scale', 1800, 10000),
('Enterprise', 2500, 15000);


 INSERT INTO fraud_detection.PlanLayerJoin (PlanId, LayerId) VALUES
-- Starter Lite
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter Lite'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Name Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter Lite'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Email Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter Lite'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Address validation layer')),
-- Starter
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Name Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Email Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Address validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Starter'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Domain Validation layer')),
-- Growth
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Growth'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Name Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Growth'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Email Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Growth'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Address validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Growth'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Domain Validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Growth'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Geolocation Hotspot layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Growth'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'FBI layer')),
-- Scale
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Name Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Email Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Address validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Domain Validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Geolocation Hotspot layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'FBI layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Anomaly layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Scale'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Encoder-Decoder layer')),
-- Enterprise
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Name Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Email Recognition layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Address validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Domain Validation layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Geolocation Hotspot layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'FBI layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Anomaly layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Encoder-Decoder layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Historical Customer Data layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Previous Suspicious Activity layer')),
((SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = 'Enterprise'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Zip Code Proximity layer'));

INSERT INTO fraud_detection.AddOns (AddOnName, Price) VALUES
('Geolocation Hotspot', 200),
('FBI', 200),
('Anomaly', 200),
('Encoder-Decoder', 200),
('Historical Customer Data', 200),
('Previous Suspicious Activity', 200),
('Zip Code Proximity', 200);

INSERT INTO fraud_detection.AddOnLayerJoin (AddOnId, LayerId) VALUES
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Geolocation Hotspot'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Geolocation Hotspot layer')),
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'FBI'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'FBI layer')),
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Anomaly'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Anomaly layer')),
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Encoder-Decoder'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Encoder-Decoder layer')),
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Historical Customer Data'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Historical Customer Data layer')),
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Previous Suspicious Activity'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Previous Suspicious Activity layer')),
((SELECT AddOnId FROM fraud_detection.AddOns WHERE AddOnName = 'Zip Code Proximity'), (SELECT id FROM fraud_detection.fortza_layers WHERE layer_name = 'Zip Code Proximity layer'));

COMMIT;