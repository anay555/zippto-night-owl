-- Q01 | Delivered orders after cleaning, all 16 weeks
SELECT count(*) AS delivered_orders FROM delivered;

-- Q02 | Net GMV by city since launch, ranked (INR)
SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS rank,
       city, sum(net_gmv) AS net_gmv
FROM launched GROUP BY city ORDER BY rank;

-- Q03 | Night share of delivered orders since launch (%)
SELECT round(100.0*countif(band='Night')/count(*),4) AS night_pct
FROM launched;

-- Q04 | Gross average order value (INR)
SELECT band, round(avg(gmv),2) AS aov
FROM launched GROUP BY band ORDER BY band DESC;

-- Q05 | Delivered within promise (%)
SELECT band, round(100.0*avg(on_time::INT),4) AS on_time_pct
FROM launched GROUP BY band ORDER BY band DESC;

-- Q06 | Contribution per order including every store-night (INR)
SELECT band, round(sum(cm)/sum(orders),2) AS cm_per_order
FROM ledger GROUP BY band ORDER BY band DESC;

-- Q07 | Lowest night contribution per order (INR)
SELECT city, round(sum(cm)/sum(orders),2) AS cm_per_order
FROM ledger WHERE band='Night' GROUP BY city
ORDER BY sum(cm)/sum(orders) LIMIT 1;

-- Q08 | Night customers with two or more night orders (%)
WITH buyers AS (
  SELECT customer_id, count(*) AS n FROM launched
  WHERE band='Night' GROUP BY customer_id
)
SELECT round(100.0*countif(n>=2)/count(*),4) AS repeat_pct FROM buyers;

-- Q09 | Refunded GMV as a share of gross GMV (%)
SELECT band, round(100.0*sum(refund)/sum(gmv),4) AS refund_pct
FROM launched GROUP BY band ORDER BY band DESC;

-- Q10 | Duplicate event rows removed before exclusions
SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw_orders;

-- Q11 | UTC timestamps in the original file
SELECT count(*) AS utc_rows FROM raw_orders WHERE ends_with(created_at,'Z');

-- Q12 | Night orders per assigned user and relative lift
WITH users AS (
  SELECT a.customer_id, a.experiment_group AS arm, count(l.order_id) AS n
  FROM assignments a LEFT JOIN launched l
    ON a.customer_id=l.customer_id AND l.band='Night' GROUP BY 1,2
), means AS (
  SELECT avg(n) FILTER (arm='free_delivery') AS f,
         avg(n) FILTER (arm='control') AS c FROM users
)
SELECT round(f,6) AS free_delivery, round(c,6) AS control,
       round(100*(f/c-1),4) AS lift_pct FROM means;
