-- Daily active accounts with a rolling seven-day mean, by plan tier.
WITH daily AS (
    SELECT
        date_trunc('day', e.occurred_at)::date AS day,
        a.plan_tier,
        COUNT(DISTINCT e.account_id)           AS active_accounts
    FROM events e
    JOIN accounts a ON a.id = e.account_id
    WHERE e.occurred_at >= now() - interval '60 days'
      AND e.kind IN ('login', 'api_call')
    GROUP BY 1, 2
)
SELECT
    day,
    plan_tier,
    active_accounts,
    ROUND(AVG(active_accounts) OVER (
        PARTITION BY plan_tier
        ORDER BY day
        ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
    ), 2) AS mean_7d
FROM daily
ORDER BY plan_tier, day;
