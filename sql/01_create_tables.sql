-- 01_create_tables.sql
CREATE SCHEMA IF NOT EXISTS zippto;
SET search_path TO zippto;

DROP TABLE IF EXISTS raw_orders CASCADE;
CREATE TABLE raw_orders (
    order_id TEXT, customer_id TEXT, store_id TEXT, rider_id TEXT, city TEXT,
    created_at TEXT, source_system TEXT, status TEXT, gmv NUMERIC(12,2),
    discount NUMERIC(12,2), delivery_fee NUMERIC(12,2), promo_code TEXT,
    promised_minutes INTEGER, delivered_minutes NUMERIC(8,2), is_test BOOLEAN
);

DROP TABLE IF EXISTS stores CASCADE;
CREATE TABLE stores (store_id TEXT PRIMARY KEY, city TEXT, night_enabled BOOLEAN);
DROP TABLE IF EXISTS rider_hour_cost CASCADE;
CREATE TABLE rider_hour_cost (hour INTEGER PRIMARY KEY, rider_cost_per_order NUMERIC(10,2));
DROP TABLE IF EXISTS experiment_assignment CASCADE;
CREATE TABLE experiment_assignment (customer_id TEXT PRIMARY KEY, experiment_group TEXT, assigned_at DATE);
