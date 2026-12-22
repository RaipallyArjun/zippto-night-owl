-- Cleaning pipeline (DuckDB). Put the unzipped dataset in ./raw and run: python run.py
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('raw/orders.csv', header=true, types={'created_at':'VARCHAR','city':'VARCHAR'});
CREATE OR REPLACE TABLE stores AS SELECT * FROM read_csv('raw/stores.csv');
CREATE OR REPLACE TABLE customers AS SELECT * FROM read_csv('raw/customers.csv');
CREATE OR REPLACE TABLE assignment AS SELECT * FROM read_csv('raw/experiment_assignment.csv');
CREATE OR REPLACE TABLE rider_cost AS SELECT * FROM read_csv('raw/cost_rider_by_hour.csv');

-- 1. Timestamps to IST (legacy_pos is UTC, app is IST) and city spellings to 4 names.
--    An unknown spelling becomes NULL, and run.py asserts there are none.
CREATE OR REPLACE TABLE std AS
SELECT * EXCLUDE (city, created_at),
  CASE lower(trim(city))
    WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
    WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
    WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
    WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad' END AS city,
  replace(replace(created_at,'T',' '),'Z','')::TIMESTAMP
    + CASE WHEN source_system='legacy_pos' THEN INTERVAL 330 MINUTE ELSE INTERVAL 0 MINUTE END AS ts
FROM raw_orders;

-- 2. One row per (order_id, status). Done AFTER step 1, so the app and POS copies match.
CREATE OR REPLACE TABLE dedup AS
SELECT * FROM std
QUALIFY row_number() OVER (PARTITION BY order_id, status ORDER BY source_system) = 1;

-- 3. Drop test orders.
CREATE OR REPLACE TABLE clean AS SELECT * FROM dedup WHERE NOT is_test AND customer_id <> 'C_TEST_QA';

-- 4. Refunds are separate negative rows with id '<order_id>-R' and a later timestamp.
--    Attach each to its ORIGINAL order so a night order's refund stays a night refund.
CREATE OR REPLACE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS order_id, -sum(gmv) AS refund
FROM clean WHERE status='REFUNDED' GROUP BY 1;

CREATE OR REPLACE TABLE orders AS
SELECT c.order_id, c.customer_id, c.store_id, s.night_enabled, c.city, c.ts,
  hour(c.ts) AS hr, hour(c.ts) < 4 AS night, c.ts >= TIMESTAMP '2026-09-28' AS since_launch,
  date_trunc('week', c.ts)::DATE AS week,
  c.gmv, c.discount, c.delivery_fee, coalesce(r.refund,0) AS refund,
  c.delivered_minutes <= c.promised_minutes AS on_time,
  0.22*(c.gmv-c.discount) + c.delivery_fee AS net_revenue,
  rc.rider_cost_per_order AS rider_cost, 7.0 AS packaging,
  a.experiment_group
FROM clean c
JOIN stores s USING (store_id)
JOIN rider_cost rc ON rc.hour = hour(c.ts)
LEFT JOIN refunds r USING (order_id)
LEFT JOIN assignment a USING (customer_id)
WHERE c.status='DELIVERED';

-- 5. Night store cost: Rs 2,300 x every night-enabled store x every night since launch,
--    including nights with no orders. Allocated evenly over that city-week's night orders,
--    so any slice by city/week still adds up to the true total.
CREATE OR REPLACE TABLE store_nights AS
SELECT s.city, s.store_id, d::DATE AS night_date, date_trunc('week', d)::DATE AS week, 2300.0 AS cost
FROM stores s,
     (SELECT unnest(generate_series(TIMESTAMP '2026-09-28',
        (SELECT date_trunc('day', max(ts)) FROM orders), INTERVAL 1 DAY)) AS d)
WHERE s.night_enabled;

CREATE OR REPLACE TABLE alloc AS
SELECT sn.city, sn.week, sn.cost / n.n AS store_cost
FROM (SELECT city, week, sum(cost) cost FROM store_nights GROUP BY ALL) sn
JOIN (SELECT city, week, count(*) n FROM orders WHERE night AND since_launch GROUP BY ALL) n USING (city, week);

CREATE OR REPLACE TABLE econ AS
SELECT o.*, coalesce(a.store_cost,0) AS store_cost,
  o.net_revenue - o.rider_cost - o.packaging - coalesce(a.store_cost,0) AS cm
FROM orders o LEFT JOIN alloc a ON o.night AND o.since_launch AND a.city=o.city AND a.week=o.week;
