-- Seller scorecard. Order-level outcomes (lateness, review) are attributed to every
-- seller on the order, a simplification that matters little: ~10% of orders have >1 item.
CREATE OR REPLACE TABLE mart_seller_scorecard AS
WITH seller_orders AS (
    SELECT DISTINCT i.seller_id, i.order_id
    FROM fct_order_items i
),
perf AS (
    SELECT so.seller_id,
           COUNT(*)                                                       AS orders,
           SUM(CASE WHEN f.is_revenue_order THEN 0 ELSE 1 END)            AS cancelled_orders,
           COUNT(*) FILTER (WHERE f.is_delivered)                         AS delivered_orders,
           COUNT(*) FILTER (WHERE f.is_delivered AND f.is_late)           AS late_orders,
           AVG(f.review_score)                                            AS avg_review_score,
           AVG(CASE WHEN f.review_score = 1 THEN 1.0
                    WHEN f.review_score IS NOT NULL THEN 0.0 END)         AS share_one_star
    FROM seller_orders so
    JOIN fct_orders f USING (order_id)
    GROUP BY 1
),
lines AS (
    SELECT seller_id,
           SUM(price) FILTER (WHERE is_revenue_order)                     AS gmv,
           COUNT(*) FILTER (WHERE is_revenue_order)                       AS items,
           AVG(CASE WHEN carrier_at > shipping_limit_date THEN 1.0 ELSE 0.0 END)
               FILTER (WHERE carrier_at IS NOT NULL)                      AS late_handover_rate
    FROM fct_order_items
    GROUP BY 1
)
SELECT p.seller_id,
       s.seller_state,
       p.orders, l.items, COALESCE(l.gmv, 0) AS gmv,
       p.cancelled_orders * 1.0 / p.orders                                AS cancel_rate,
       p.late_orders * 1.0 / NULLIF(p.delivered_orders, 0)                AS late_delivery_rate,
       l.late_handover_rate,
       p.avg_review_score,
       p.share_one_star,
       CASE
           WHEN p.orders < 30 THEN 'Too few orders'
           WHEN p.avg_review_score < 3.8 OR p.late_orders * 1.0 / NULLIF(p.delivered_orders, 0) > 0.15 THEN 'At risk'
           WHEN p.avg_review_score >= 4.3 AND p.late_orders * 1.0 / NULLIF(p.delivered_orders, 0) <= 0.05 THEN 'Strong'
           ELSE 'Average'
       END AS tier
FROM perf p
JOIN lines   l USING (seller_id)
JOIN sellers s USING (seller_id)
ORDER BY gmv DESC;
