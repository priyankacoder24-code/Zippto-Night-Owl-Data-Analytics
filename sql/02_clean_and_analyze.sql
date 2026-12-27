-- 02_clean_and_analyze.sql
SET search_path TO zippto;

-- Import CSVs into raw_orders, stores, rider_hour_cost, experiment_assignment using
-- your PostgreSQL client Import/Export UI or \copy (paths are local to your machine).

DROP TABLE IF EXISTS cleaned_orders CASCADE;
CREATE TABLE cleaned_orders AS
WITH normalized AS (
  SELECT r.*,
    CASE WHEN source_system='legacy_pos'
      THEN (created_at::timestamptz AT TIME ZONE 'Asia/Kolkata')
      ELSE created_at::timestamp
    END AS created_ist,
    COALESCE(s.city, INITCAP(TRIM(r.city))) AS canonical_city,
    ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY
      CASE WHEN source_system='legacy_pos' THEN 0 ELSE 1 END, created_at) AS rn
  FROM raw_orders r LEFT JOIN stores s USING(store_id)
)
SELECT order_id, customer_id, store_id, rider_id, canonical_city AS city,
       created_ist, source_system, status, gmv, discount, delivery_fee, promo_code,
       promised_minutes, delivered_minutes, is_test,
       EXTRACT(HOUR FROM created_ist)::int AS hour_ist,
       CASE WHEN EXTRACT(HOUR FROM created_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS period
FROM normalized
WHERE rn=1 AND COALESCE(is_test,FALSE)=FALSE;

DROP TABLE IF EXISTS delivered_orders CASCADE;
CREATE TABLE delivered_orders AS
SELECT * FROM cleaned_orders WHERE status='DELIVERED';

DROP TABLE IF EXISTS linked_refunds CASCADE;
CREATE TABLE linked_refunds AS
SELECT r.*, d.created_ist AS parent_created_ist, d.city AS parent_city,
       d.customer_id AS parent_customer_id, d.store_id AS parent_store_id,
       CASE WHEN EXTRACT(HOUR FROM d.created_ist) BETWEEN 0 AND 3 THEN 'Night' ELSE 'Day' END AS parent_period
FROM cleaned_orders r
JOIN delivered_orders d ON d.order_id = regexp_replace(r.order_id, '-R$', '')
WHERE r.status='REFUNDED';

-- All 12 business answers / queries
-- Q1
SELECT COUNT(*) AS delivered_orders_all_weeks FROM delivered_orders;

-- Q2: net GMV by original-order city since launch
WITH launched AS (
  SELECT * FROM delivered_orders WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
), refunds AS (
  SELECT parent_city AS city, SUM(gmv) AS negative_refund_gmv
  FROM linked_refunds WHERE parent_created_ist >= TIMESTAMP '2026-09-28 00:00:00'
  GROUP BY parent_city
)
SELECT l.city, SUM(l.gmv) + COALESCE(MAX(r.negative_refund_gmv),0) AS net_gmv
FROM launched l LEFT JOIN refunds r ON r.city=l.city
GROUP BY l.city ORDER BY net_gmv DESC;

-- Q3
SELECT 100.0 * COUNT(*) FILTER (WHERE period='Night') / COUNT(*) AS night_order_share_pct
FROM delivered_orders WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00';

-- Q4
SELECT period, SUM(gmv)/COUNT(*) AS aov_inr, COUNT(*) AS orders
FROM delivered_orders WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY period;

-- Q5
SELECT period, 100.0 * COUNT(*) FILTER (WHERE delivered_minutes <= promised_minutes) / COUNT(*) AS on_time_pct
FROM delivered_orders WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00'
GROUP BY period;

-- Q6: refund-linked GMV reduces the goods-margin component. Night store costs
-- include every enabled store for each launch-period calendar night, including zero-order store-nights.
WITH launched AS (
 SELECT d.*, c.rider_cost_per_order,
        0.22*(d.gmv-d.discount)+d.delivery_fee AS revenue_before_refund
 FROM delivered_orders d JOIN rider_hour_cost c ON c.hour=d.hour_ist
 WHERE d.created_ist >= TIMESTAMP '2026-09-28 00:00:00'
), refund_by_period AS (
 SELECT parent_period AS period, SUM(-gmv) AS refund_gmv
 FROM linked_refunds WHERE parent_created_ist >= TIMESTAMP '2026-09-28 00:00:00'
 GROUP BY parent_period
), store_cost AS (
 SELECT
   (SELECT COUNT(*) FROM stores WHERE night_enabled) *
   (SELECT COUNT(*) FROM generate_series(
      DATE '2026-09-28',
      (SELECT MAX(created_ist::date) FROM launched),
      INTERVAL '1 day'
   )) * 2300.0 AS amount
), totals AS (
 SELECT period, COUNT(*) AS orders,
        SUM(revenue_before_refund-rider_cost_per_order-7.0) AS margin_before_refunds
 FROM launched GROUP BY period
)
SELECT t.period,
 (t.margin_before_refunds - 0.22*COALESCE(r.refund_gmv,0)
  - CASE WHEN t.period='Night' THEN (SELECT amount FROM store_cost) ELSE 0 END) / t.orders
  AS contribution_margin_per_order
FROM totals t LEFT JOIN refund_by_period r USING(period);

-- Q7 city-level night contribution; cost allocation includes zero-order store-nights.
WITH night_orders AS (
 SELECT d.*, c.rider_cost_per_order,
        0.22*(d.gmv-d.discount)+d.delivery_fee AS revenue
 FROM delivered_orders d JOIN rider_hour_cost c ON c.hour=d.hour_ist
 WHERE d.created_ist >= TIMESTAMP '2026-09-28 00:00:00' AND d.period='Night'
), refund_city AS (
 SELECT parent_city AS city, SUM(-gmv) AS refund_gmv
 FROM linked_refunds WHERE parent_created_ist >= TIMESTAMP '2026-09-28 00:00:00' AND parent_period='Night'
 GROUP BY parent_city
), night_count AS (
 SELECT COUNT(DISTINCT created_ist::date) AS n FROM night_orders
), city_cost AS (
 SELECT city, COUNT(*) * (SELECT n FROM night_count) * 2300.0 AS store_cost
 FROM stores WHERE night_enabled GROUP BY city
)
SELECT n.city,
 (SUM(n.revenue-n.rider_cost_per_order-7.0)
  - 0.22*COALESCE(MAX(r.refund_gmv),0)
  - COALESCE(MAX(c.store_cost),0)) / COUNT(*) AS contribution_per_night_order
FROM night_orders n LEFT JOIN refund_city r USING(city)
LEFT JOIN city_cost c USING(city)
GROUP BY n.city ORDER BY contribution_per_night_order LIMIT 1;

-- Q8
WITH customer_nights AS (
 SELECT customer_id, COUNT(*) AS night_orders FROM delivered_orders
 WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00' AND period='Night'
 GROUP BY customer_id
)
SELECT 100.0*COUNT(*) FILTER(WHERE night_orders>=2)/COUNT(*) AS night_repeat_rate_pct
FROM customer_nights;

-- Q9
WITH g AS (
 SELECT period, SUM(gmv) AS delivered_gmv FROM delivered_orders
 WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY period
), r AS (
 SELECT parent_period AS period, SUM(-gmv) AS refund_gmv FROM linked_refunds
 WHERE parent_created_ist >= TIMESTAMP '2026-09-28 00:00:00' GROUP BY parent_period
)
SELECT g.period, 100.0*COALESCE(r.refund_gmv,0)/g.delivered_gmv AS refund_rate_pct
FROM g LEFT JOIN r USING(period);

-- Q10
SELECT COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_order_rows_removed FROM raw_orders;

-- Q11
SELECT COUNT(*) AS raw_utc_timestamp_rows FROM raw_orders WHERE source_system='legacy_pos';

-- Q12: denominator includes assigned customers with zero night orders.
WITH user_orders AS (
 SELECT customer_id, COUNT(*) AS night_orders FROM delivered_orders
 WHERE created_ist >= TIMESTAMP '2026-09-28 00:00:00' AND period='Night'
 GROUP BY customer_id
), rates AS (
 SELECT e.experiment_group, COUNT(DISTINCT e.customer_id) AS assigned_users,
        SUM(COALESCE(u.night_orders,0)) AS night_orders,
        SUM(COALESCE(u.night_orders,0))::numeric/COUNT(DISTINCT e.customer_id) AS orders_per_user
 FROM experiment_assignment e LEFT JOIN user_orders u USING(customer_id)
 GROUP BY e.experiment_group
)
SELECT *, 100.0 * (
 (SELECT orders_per_user FROM rates WHERE experiment_group='free_delivery') /
 (SELECT orders_per_user FROM rates WHERE experiment_group='control') - 1
) AS lift_pct
FROM rates;
