# Twelve answers with executable DuckDB queries

Run sql/clean.sql first. Money is INR. Q1 covers all weeks, Q10 and Q11 use raw rows. Other questions cover the launch period.

| # | Question | Answer | SQL |
|---|---|---|---|
| 01 | Delivered orders after cleaning, all 16 weeks | 316,981 | `SELECT count(*) AS delivered_orders FROM delivered;` |
| 02 | Net GMV by city since launch, ranked (INR) | 1 · Bengaluru · 32,123,771.74 / 2 · Mumbai · 29,164,027.49 / 3 · Gurugram · 17,017,372.66 / 4 · Hyderabad · 16,815,852.52 | `SELECT rank() OVER (ORDER BY sum(net_gmv) DESC) AS rank, city, sum(net_gmv) AS net_gmv FROM launched GROUP BY city ORDER BY rank;` |
| 03 | Night share of delivered orders since launch (%) | 16.8904 | `SELECT round(100.0*countif(band='Night')/count(*),4) AS night_pct FROM launched;` |
| 04 | Gross average order value (INR) | Night · 475.08 / Day · 575.30 | `SELECT band, round(avg(gmv),2) AS aov FROM launched GROUP BY band ORDER BY band DESC;` |
| 05 | Delivered within promise (%) | Night · 80.3122 / Day · 66.5840 | `SELECT band, round(100.0*avg(on_time::INT),4) AS on_time_pct FROM launched GROUP BY band ORDER BY band DESC;` |
| 06 | Contribution per order including every store-night (INR) | Night · -21.52 / Day · 97.17 | `SELECT band, round(sum(cm)/sum(orders),2) AS cm_per_order FROM ledger GROUP BY band ORDER BY band DESC;` |
| 07 | Lowest night contribution per order (INR) | Hyderabad · -52.14 | `SELECT city, round(sum(cm)/sum(orders),2) AS cm_per_order FROM ledger WHERE band='Night' GROUP BY city ORDER BY sum(cm)/sum(orders) LIMIT 1;` |
| 08 | Night customers with two or more night orders (%) | 85.7159 | `WITH buyers AS ( SELECT customer_id, count(*) AS n FROM launched WHERE band='Night' GROUP BY customer_id ) SELECT round(100.0*countif(n>=2)/count(*),4) AS repeat_pct FROM buyers;` |
| 09 | Refunded GMV as a share of gross GMV (%) | Night · 2.7188 / Day · 1.8104 | `SELECT band, round(100.0*sum(refund)/sum(gmv),4) AS refund_pct FROM launched GROUP BY band ORDER BY band DESC;` |
| 10 | Duplicate event rows removed before exclusions | 3,702 | `SELECT count(*)-count(DISTINCT order_id) AS duplicates FROM raw_orders;` |
| 11 | UTC timestamps in the original file | 102,224 | `SELECT count(*) AS utc_rows FROM raw_orders WHERE ends_with(created_at,'Z');` |
| 12 | Night orders per assigned user and relative lift | Free 0.746706 · Control 0.650129 · Lift 14.8550% | `WITH users AS ( SELECT a.customer_id, a.experiment_group AS arm, count(l.order_id) AS n FROM assignments a LEFT JOIN launched l ON a.customer_id=l.customer_id AND l.band='Night' GROUP BY 1,2 ), means AS ( SELECT avg(n) FILTER (arm='free_delivery') AS f, avg(n) FILTER (arm='control') AS c FROM users ) SELECT round(f,6) AS free_delivery, round(c,6) AS control, round(100*(f/c-1),4) AS lift_pct FROM means;` |
