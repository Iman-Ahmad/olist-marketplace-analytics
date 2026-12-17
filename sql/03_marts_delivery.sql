-- Review score by how late (or early) the order arrived. delay_days > 0 means late.
CREATE OR REPLACE TABLE mart_delivery_review AS
WITH base AS (
    SELECT review_score, delay_days,
           CASE WHEN delay_days <= 0 THEN 'On time or early'
                WHEN delay_days <= 3 THEN '1-3 days late'
                WHEN delay_days <= 7 THEN '4-7 days late'
                ELSE '8+ days late' END AS bucket,
           CASE WHEN delay_days <= 0 THEN 1
                WHEN delay_days <= 3 THEN 2
                WHEN delay_days <= 7 THEN 3
                ELSE 4 END AS bucket_order
    FROM fct_orders
    WHERE is_delivered AND review_score IS NOT NULL
)
SELECT bucket, bucket_order,
       COUNT(*)                                           AS orders,
       AVG(review_score)                                  AS avg_review_score,
       AVG(CASE WHEN review_score = 1 THEN 1.0 ELSE 0.0 END) AS share_one_star,
       AVG(CASE WHEN review_score = 5 THEN 1.0 ELSE 0.0 END) AS share_five_star
FROM base
GROUP BY bucket, bucket_order
ORDER BY bucket_order;

-- Delivery speed and satisfaction by the customer's state.
CREATE OR REPLACE TABLE mart_state_delivery AS
SELECT customer_state AS state,
       COUNT(*)                                          AS delivered_orders,
       AVG(delivery_days)                                AS avg_delivery_days,
       AVG(CASE WHEN is_late THEN 1.0 ELSE 0.0 END)      AS late_rate,
       AVG(review_score)                                 AS avg_review_score
FROM fct_orders
WHERE is_delivered
GROUP BY 1
HAVING COUNT(*) >= 100
ORDER BY late_rate DESC;

-- Monthly late-delivery rate, to see whether service quality moved with volume.
CREATE OR REPLACE TABLE mart_monthly_delivery AS
SELECT purchase_month AS month,
       COUNT(*)                                          AS delivered_orders,
       AVG(delivery_days)                                AS avg_delivery_days,
       AVG(CASE WHEN is_late THEN 1.0 ELSE 0.0 END)      AS late_rate,
       AVG(review_score)                                 AS avg_review_score
FROM fct_orders
WHERE is_delivered
GROUP BY 1
ORDER BY 1;
