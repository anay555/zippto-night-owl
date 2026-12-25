-- One row per randomized customer, including people who never ordered.
CREATE TABLE participants AS
WITH baseline AS (
  SELECT customer_id,count(*) AS before_n,sum(gmv) AS before_gmv
  FROM delivered WHERE placed < DATE '2026-09-28' GROUP BY 1
), post AS (
  SELECT customer_id, countif(band='Day') AS day_n,
         countif(band='Night') AS n,
         sum(gmv) FILTER (band='Night') AS basket,
         sum(variable_cm) FILTER (band='Night') AS incremental,
         sum(variable_cm) AS all_variable,
         sum(cm) FILTER (band='Night') AS contribution, sum(cm) AS total_cm
  FROM economics GROUP BY 1
)
SELECT a.customer_id,a.experiment_group AS arm,c.city,
       a.assigned_at-c.signup_date AS tenure,
       coalesce(before_n,0) AS pre,coalesce(before_gmv,0) AS pre_gmv,
       coalesce(day_n,0) AS day_n, coalesce(n,0) AS n,
       coalesce(basket,0) AS basket, coalesce(incremental,0) AS incremental,
       coalesce(all_variable,0) AS all_variable,
       coalesce(contribution,0) AS contribution, coalesce(total_cm,0) AS total_cm
FROM assignments a JOIN customers c USING(customer_id)
LEFT JOIN baseline USING(customer_id) LEFT JOIN post USING(customer_id)
ORDER BY a.customer_id;

CREATE VIEW weekly_users AS
SELECT customer_id,1+((service_date-DATE '2026-09-28')//7) AS wk,count(*) AS n
FROM launched WHERE band='Night' GROUP BY 1,2;

-- Standardize each price policy to the same population within each city.
-- Include zero-order customers and subtract each city's fixed bill only once.
CREATE VIEW price_inputs AS
WITH footprint AS (
  SELECT city,count(DISTINCT store_id) AS stores, count(DISTINCT service_date) AS nights,
         sum(fixed) AS bill FROM calendar GROUP BY city
), samples AS (
  SELECT city,arm,count(*) AS assigned,avg(n) AS orders_per_user,
         avg(incremental) AS variable_per_user,
         var_samp(incremental) AS var_cm, var_samp(n) AS var_orders,
         covar_samp(incremental,n) AS cov_cm_orders
  FROM participants GROUP BY city,arm
)
SELECT *,sum(assigned) OVER (PARTITION BY city)::INT AS population
FROM samples JOIN footprint USING(city);
