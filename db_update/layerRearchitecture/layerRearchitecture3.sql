CREATE MATERIALIZED VIEW fraud_detection.user_subscription_view AS
WITH combined_layers AS (
    SELECT 
        au.email,
        au.sub,
        au.id AS user_id,
        s.subscriptionid,
        s.planid,
        s.startdate,
        s.enddate,
        s.isactive,
        fl.id AS layer_id,
        fl.layer_name,
        'plan' AS source
    FROM fraud_detection.app_users au
    JOIN fraud_detection.subscriptions s ON au.id = s.userid
    JOIN fraud_detection.planlayerjoin plj ON plj.planid = s.planid
    JOIN fraud_detection.fortza_layers fl ON fl.id = plj.layerid

    UNION ALL

    SELECT 
        au.email,
        au.sub,
        au.id AS user_id,
        s.subscriptionid,
        s.planid,
        s.startdate,
        s.enddate,
        s.isactive,
        fl.id AS layer_id,
        fl.layer_name,
        'addon' AS source
    FROM fraud_detection.app_users au
    JOIN fraud_detection.subscriptions s ON au.id = s.userid
    JOIN fraud_detection.subscriptionaddonjoin sadj ON sadj.subscriptionid = s.subscriptionid
    JOIN fraud_detection.addonlayerjoin aolj ON aolj.addonid = sadj.addonid
    JOIN fraud_detection.fortza_layers fl ON fl.id = aolj.layerid
)

SELECT 
    email,
    sub,
    user_id,
    subscriptionid,
    planid,
    startdate,
    enddate,
    isactive,
    JSON_AGG(DISTINCT JSONB_BUILD_OBJECT(
        'layer_id', layer_id,
        'layer_name', layer_name,
        'source', source
    )) AS layer_metadata
FROM combined_layers
GROUP BY 
    email, sub, user_id, subscriptionid, planid, startdate, enddate, isactive;



CREATE INDEX user_subscription_view_sub_idx
ON fraud_detection.user_subscription_view(sub);

CLUSTER fraud_detection.user_subscription_view USING user_subscription_view_sub_idx;

ALTER TABLE fraud_detection.fortza_layers DROP COLUMN available_tier;
