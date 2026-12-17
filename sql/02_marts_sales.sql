-- Headline numbers (revenue = product price only; freight is reported separately).
CREATE OR REPLACE TABLE mart_kpis AS
WITH per_customer AS (
    SELECT customer_unique_id, COUNT(DISTINCT order_id) AS n_orders
    FROM fct_orders WHERE is_revenue_order GROUP BY 1
)
SELECT
    (SELECT SUM(price)         FROM fct_order_items WHERE is_revenue_order) AS gmv,
    (SELECT SUM(freight_value) FROM fct_order_items WHERE is_revenue_order) AS freight,
    (SELECT COUNT(*)           FROM fct_orders WHERE is_revenue_order)      AS orders,
    (SELECT COUNT(*)           FROM per_customer)                           AS customers,
    (SELECT AVG(CASE WHEN n_orders > 1 THEN 1.0 ELSE 0.0 END) FROM per_customer) AS repeat_customer_rate,
    (SELECT AVG(CASE WHEN is_late THEN 1.0 ELSE 0.0 END) FROM fct_orders WHERE is_delivered) AS late_delivery_rate,
    (SELECT AVG(review_score)  FROM fct_orders WHERE review_score IS NOT NULL) AS avg_review_score,
    (SELECT MEDIAN(delivery_days) FROM fct_orders WHERE is_delivered)       AS median_delivery_days;

CREATE OR REPLACE TABLE mart_monthly_sales AS
WITH m AS (
    SELECT purchase_month AS month,
           COUNT(DISTINCT order_id)           AS orders,
           COUNT(*)                           AS items,
           COUNT(DISTINCT customer_unique_id) AS customers,
           SUM(price)                         AS gmv,
           SUM(freight_value)                 AS freight
    FROM fct_order_items
    WHERE is_revenue_order
    GROUP BY 1
)
SELECT month, orders, items, customers, gmv, freight,
       gmv / orders                                         AS avg_order_value,
       gmv / LAG(gmv) OVER (ORDER BY month) - 1             AS gmv_growth_mom
FROM m
ORDER BY month;

-- Category revenue with a Pareto flag: group "A" = categories that together make up 80% of revenue.
CREATE OR REPLACE TABLE mart_category_sales AS
WITH c AS (
    SELECT category_en AS category,
           SUM(price)                  AS gmv,
           COUNT(*)                    AS items,
           COUNT(DISTINCT order_id)    AS orders,
           AVG(price)                  AS avg_price
    FROM fct_order_items
    WHERE is_revenue_order
    GROUP BY 1
),
s AS (
    SELECT *, gmv / SUM(gmv) OVER () AS gmv_share FROM c
),
cum AS (
    SELECT *, SUM(gmv_share) OVER (ORDER BY gmv DESC) AS cum_share FROM s
)
SELECT category, gmv, items, orders, avg_price, gmv_share, cum_share,
       ROW_NUMBER() OVER (ORDER BY gmv DESC)                        AS rank,
       CASE WHEN cum_share - gmv_share < 0.80 THEN 'Top 80% of revenue' ELSE 'Long tail' END AS pareto_group
FROM cum
ORDER BY gmv DESC;
