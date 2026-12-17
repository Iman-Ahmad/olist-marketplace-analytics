-- One row per order inside the analysis window, enriched with customer, payment,
-- review and delivery information. Window dates are injected by the pipeline.
CREATE OR REPLACE TABLE fct_orders AS
WITH items AS (
    SELECT order_id,
           COUNT(*)           AS n_items,
           SUM(price)         AS items_value,
           SUM(freight_value) AS freight_value
    FROM order_items
    GROUP BY order_id
),
pay AS (
    SELECT order_id,
           SUM(payment_value)               AS paid_value,
           arg_max(payment_type, payment_value) AS main_payment_type
    FROM payments
    GROUP BY order_id
)
SELECT
    o.order_id,
    c.customer_unique_id,                       -- the real person; customer_id is per order
    c.customer_state,
    o.order_status,
    o.order_purchase_timestamp                  AS purchased_at,
    CAST(date_trunc('month', o.order_purchase_timestamp) AS DATE) AS purchase_month,
    o.order_delivered_carrier_date              AS carrier_at,
    o.order_delivered_customer_date             AS delivered_at,
    o.order_estimated_delivery_date             AS estimated_at,
    o.order_status NOT IN ('canceled', 'unavailable')                      AS is_revenue_order,
    (o.order_status = 'delivered' AND o.order_delivered_customer_date IS NOT NULL) AS is_delivered,
    COALESCE(i.n_items, 0)                      AS n_items,
    COALESCE(i.items_value, 0)                  AS items_value,
    COALESCE(i.freight_value, 0)                AS freight_value,
    p.paid_value,
    p.main_payment_type,
    r.review_score,
    (epoch(o.order_delivered_customer_date) - epoch(o.order_purchase_timestamp)) / 86400.0
                                                AS delivery_days,
    (epoch(o.order_delivered_customer_date) - epoch(o.order_estimated_delivery_date)) / 86400.0
                                                AS delay_days,
    (o.order_delivered_customer_date > o.order_estimated_delivery_date)     AS is_late
FROM orders o
JOIN customers c USING (customer_id)
LEFT JOIN items i ON i.order_id = o.order_id
LEFT JOIN pay   p ON p.order_id = o.order_id
LEFT JOIN reviews r ON r.order_id = o.order_id
WHERE o.order_purchase_timestamp >= CAST('{window_start}' AS TIMESTAMP)
  AND o.order_purchase_timestamp <  CAST('{window_end}' AS TIMESTAMP) + INTERVAL 1 DAY;

-- One row per order line, with the order context and the English category.
CREATE OR REPLACE TABLE fct_order_items AS
SELECT
    i.order_id,
    i.order_item_id,
    i.product_id,
    i.seller_id,
    i.price,
    i.freight_value,
    i.shipping_limit_date,
    p.category_en,
    f.customer_unique_id,
    f.purchased_at,
    f.purchase_month,
    f.carrier_at,
    f.order_status,
    f.is_revenue_order,
    f.is_delivered,
    f.is_late,
    f.review_score
FROM order_items i
JOIN fct_orders f USING (order_id)
JOIN products   p USING (product_id);
