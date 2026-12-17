-- Products with enough sales for a demand model (threshold injected by the pipeline).
CREATE OR REPLACE TABLE mart_product_stats AS
SELECT product_id,
       ANY_VALUE(category_en) AS category,
       COUNT(*)               AS units,
       SUM(price)             AS revenue,
       AVG(price)             AS avg_price
FROM fct_order_items
WHERE is_revenue_order
GROUP BY product_id
HAVING COUNT(*) >= {min_units};

-- Weekly units per qualifying product. Weeks without sales are absent here and are
-- filled with zero in Python. Only complete Monday-Sunday weeks are kept.
CREATE OR REPLACE TABLE mart_product_weekly_demand AS
SELECT CAST(date_trunc('week', purchased_at) AS DATE) AS week_start,
       product_id,
       COUNT(*) AS units
FROM fct_order_items
WHERE is_revenue_order
  AND product_id IN (SELECT product_id FROM mart_product_stats)
  AND CAST(date_trunc('week', purchased_at) AS DATE)
      BETWEEN CAST('{first_week}' AS DATE) AND CAST('{last_week}' AS DATE)
GROUP BY 1, 2;
