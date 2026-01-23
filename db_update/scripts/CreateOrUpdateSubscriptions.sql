BEGIN;

WITH user_cte AS (
  SELECT ID AS user_id
  FROM fraud_detection.app_users
  WHERE email = ''  --'himanshu@t.digital'
),
plan_cte AS (
  SELECT PlanId AS plan_id
  FROM fraud_detection.Plans
  WHERE PlanName = ''   --'Starter'
),
insert_subscription AS (
  INSERT INTO fraud_detection.Subscriptions (UserId, PlanId, StartDate, EndDate, IsActive)
  SELECT user_cte.user_id, plan_cte.plan_id, CURRENT_DATE, CURRENT_DATE + INTERVAL '6 months', TRUE
  FROM user_cte, plan_cte
  RETURNING SubscriptionId
),
addon_cte AS (
  SELECT AddOnId AS addon_id
  FROM fraud_detection.AddOns
  WHERE AddOnName = ''  --'Encoder-Decoder'
)
INSERT INTO fraud_detection.SubscriptionAddOnJoin (SubscriptionId, AddOnId)
SELECT insert_subscription.SubscriptionId, addon_cte.addon_id
FROM insert_subscription, addon_cte;

COMMIT;



-- refresh the materaizlized view after creating the subscription
-- REFRESH MATERIALIZED VIEW fraud_detection.user_subscription_view;


-- UPDATE SUBSCRIPTIONS 

BEGIN;

UPDATE fraud_detection.Subscriptions
SET PlanId = (
    SELECT PlanId FROM fraud_detection.Plans WHERE PlanName = '' --Enterprise
)
WHERE UserId = (
    SELECT ID FROM fraud_detection.app_users WHERE email = '' --himanshu@t.digital
)
AND IsActive = TRUE;


DELETE FROM fraud_detection.SubscriptionAddOnJoin
WHERE SubscriptionId IN (
    SELECT SubscriptionId
    FROM fraud_detection.Subscriptions
    WHERE UserId = (
        SELECT ID FROM fraud_detection.app_users WHERE email = '' --himanshu@t.digital
    )
    AND IsActive = TRUE
);

INSERT INTO fraud_detection.SubscriptionAddOnJoin (SubscriptionId, AddOnId)
SELECT s.SubscriptionId, a.AddOnId
FROM fraud_detection.Subscriptions s
JOIN fraud_detection.AddOns a ON a.AddOnName = '' --Historical Customer Data
WHERE s.UserId = (
    SELECT ID FROM fraud_detection.app_users WHERE email = '' --himanshu@t.digital
)
AND s.IsActive = TRUE;

REFRESH MATERIALIZED VIEW fraud_detection.user_subscription_view;

COMMIT;


-- SUBSCRIPTION WITHOUT ADD ON 

BEGIN;

WITH user_cte AS (
  SELECT ID AS user_id
  FROM fraud_detection.app_users
  WHERE email = ''  -- e.g. 'kimberly@t.digital'
),
plan_cte AS (
  SELECT PlanId AS plan_id
  FROM fraud_detection.Plans
  WHERE PlanName = ''  -- e.g. 'Enterprise'
)
INSERT INTO fraud_detection.Subscriptions (UserId, PlanId, StartDate, EndDate, IsActive)
SELECT user_cte.user_id, plan_cte.plan_id, CURRENT_DATE, CURRENT_DATE + INTERVAL '6 months', TRUE
FROM user_cte, plan_cte;

REFRESH MATERIALIZED VIEW fraud_detection.user_subscription_view;

COMMIT;