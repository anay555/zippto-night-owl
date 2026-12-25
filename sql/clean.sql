-- Run from the project root with DuckDB. Keep the unparsed string for the UTC audit.
CREATE TABLE raw_orders AS
SELECT * FROM read_csv('raw/orders.csv', types={
  'created_at':'VARCHAR', 'gmv':'DECIMAL(12,2)', 'discount':'DECIMAL(12,2)',
  'delivery_fee':'DECIMAL(12,2)'});
CREATE TABLE customers AS FROM 'raw/customers.csv';
CREATE TABLE assignments AS FROM 'raw/experiment_assignment.csv';
CREATE TABLE stores AS FROM 'raw/stores.csv';
CREATE TABLE riders AS FROM 'raw/riders.csv';
CREATE TABLE rates AS FROM 'raw/cost_rider_by_hour.csv';
CREATE TABLE costs AS SELECT * FROM read_json_auto('raw/cost_sheet.json');

CREATE TABLE normalized AS
SELECT o.* EXCLUDE (city,created_at,source_system), s.city, s.night_enabled,
       CASE WHEN source_system='legacy_pos'
              THEN created_at::TIMESTAMPTZ AT TIME ZONE 'Asia/Kolkata'
            WHEN source_system='app' THEN created_at::TIMESTAMP
       END AS placed
FROM raw_orders o LEFT JOIN stores s USING (store_id);

-- The build checks that each order_id resolves to one distinct normalized row.
-- Refund IDs retain their suffix until after deduplication.
CREATE TABLE events AS SELECT DISTINCT * FROM normalized;
CREATE VIEW real_events AS SELECT * FROM events WHERE NOT is_test;
CREATE TABLE refunds AS
SELECT regexp_replace(order_id,'-R$','') AS parent_id, -sum(gmv) AS refund
FROM real_events WHERE status='REFUNDED' GROUP BY 1;

CREATE TABLE delivered AS
SELECT e.*, a.experiment_group AS arm, placed::DATE AS service_date,
       date_trunc('week',placed)::DATE AS week_start, hour(placed) AS hr,
       CASE WHEN hour(placed)<4 THEN 'Night' ELSE 'Day' END AS band,
       coalesce(f.refund,0) AS refund, gmv - coalesce(f.refund,0) AS net_gmv,
       delivered_minutes<=promised_minutes AS on_time
FROM real_events e
LEFT JOIN refunds f ON f.parent_id=e.order_id
LEFT JOIN assignments a USING (customer_id)
WHERE e.status='DELIVERED';
CREATE VIEW launched AS
SELECT * FROM delivered WHERE placed>=TIMESTAMP '2026-09-28 00:00:00';

-- The date range comes from purchases. Late refund postings can extend past it.
CREATE TABLE calendar AS
SELECT s.store_id,s.city,d::DATE AS service_date,
       c.night_store_cost_per_store_per_night_inr AS fixed
FROM stores s CROSS JOIN costs c
CROSS JOIN generate_series(DATE '2026-09-28',
    (SELECT max(service_date) FROM launched), INTERVAL 1 DAY) dates(d)
WHERE s.night_enabled;

CREATE TABLE nights AS
SELECT c.*,coalesce(n,0) AS volume FROM calendar c LEFT JOIN
  (SELECT store_id,service_date,count(*) AS n FROM launched
   WHERE band='Night' GROUP BY 1,2) t USING(store_id,service_date);

-- The sheet explicitly defines revenue on gross baskets less discounts.
-- Refunds reduce net GMV. A second CM scenario also reduces the goods margin.
CREATE TABLE economics AS
WITH amounts AS (
  SELECT l.*, c.gross_margin_on_goods*(l.gmv-l.discount)+l.delivery_fee AS revenue,
         r.rider_cost_per_order AS rider, c.packaging_cost_per_order AS pack,
         CASE WHEN band='Night' THEN n.fixed/n.volume ELSE 0 END AS store_cost,
         c.gross_margin_on_goods*l.refund AS refund_hit
  FROM launched l CROSS JOIN costs c JOIN rates r ON r.hour=l.hr
  LEFT JOIN nights n ON l.store_id=n.store_id AND l.service_date=n.service_date
)
SELECT *,revenue-rider-pack AS variable_cm, variable_cm-store_cost AS cm,
       cm-refund_hit AS adjusted_cm FROM amounts;

-- Calendar-only expenses carry zero orders. They never enter AOV, service or repeat.
CREATE VIEW ledger AS
SELECT city,store_id,band,service_date,week_start,hr,arm,customer_id,
       1 AS orders,gmv,refund,net_gmv,discount,delivery_fee,revenue,rider,pack,
       store_cost,variable_cm,cm,adjusted_cm,on_time::INT AS timely
FROM economics
UNION ALL
SELECT city,store_id,'Night',service_date,date_trunc('week',service_date)::DATE,
       NULL,NULL,NULL,0,0,0,0,0,0,0,0,0,fixed,0,-fixed,-fixed,0
FROM nights WHERE volume=0;
