-- Run this as the Postgres admin after ingestion is complete.
--
-- Creates a restricted API user (lens_api) that can:
--   - SELECT on all Olist tables (read-only, no DELETE/UPDATE/DROP)
--   - SELECT + INSERT on insight_feed (Explorer writes accepted insights here)
--   - No access to system tables or schema DDL
--
-- Usage:
--   docker compose exec postgres psql -U <POSTGRES_USERNAME> -d <POSTGRES_DB> -f /tmp/setup_readonly_user.sql
--   (copy this file into the container first, or pipe it via stdin)

-- 1. Create the user — change the password before running
CREATE USER lens_api WITH PASSWORD 'change_me_before_running';

-- 2. Allow connection to the database
GRANT CONNECT ON DATABASE lens TO lens_api;
GRANT USAGE ON SCHEMA public TO lens_api;

-- 3. Read-only access on Olist tables
GRANT SELECT ON
    orders,
    order_items,
    order_payments,
    order_reviews,
    customers,
    sellers,
    products,
    product_category_name_translation,
    geolocation
TO lens_api;

-- 4. Full access on insight_feed (API-owned table)
GRANT SELECT, INSERT ON insight_feed TO lens_api;
GRANT USAGE ON SEQUENCE insight_feed_id_seq TO lens_api;

-- 5. Allow the API to ALTER insight_feed (adds verdict column on startup)
ALTER TABLE insight_feed OWNER TO lens_api;
