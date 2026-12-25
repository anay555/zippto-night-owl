"""Build the analytical tables locally from the extracted v1.1 CSVs."""

import json
import re
from pathlib import Path

import duckdb
import pandas as pd

from analysis import OUT, experiment
from metrics import summarize


def quick_view():
    """Precompute the opening table with the same buyer denominators as Explorer."""
    deliveries = pd.read_parquet(OUT / "dashboard.parquet")
    rows = {}

    def levels(frame, dim):
        yield "All", frame
        yield from frame.groupby(dim, observed=True)

    for band, period in levels(deliveries, "band"):
        for week, weekly in levels(period, "week"):
            for arm, cohort in levels(weekly, "arm"):
                places = {}
                for city, market in levels(cohort, "city"):
                    places[city] = summarize(market)
                    if city != "All":
                        for store, group in market.groupby("store", observed=True):
                            places[f"{city}/{store}"] = summarize(group)
                rows[f"{band}/{week}/{arm}"] = {
                    key: {k: round(float(m[k]), 6) for k in
                          ("orders", "gmv", "aov", "cm", "repeat", "ontime")}
                    for key, m in places.items()
                }
    (OUT / "quick.json").write_text(json.dumps(rows, separators=(",", ":"), allow_nan=False))


def audit(db):
    def count(sql):
        return db.execute(sql).fetchone()[0]

    checks = {
        "unrecognized source": """SELECT count(*) FROM raw_orders WHERE
          source_system NOT IN ('app','legacy_pos') OR
          (source_system='legacy_pos')<>ends_with(created_at,'Z')""",
        "duplicate ID after normalization": "SELECT count(*)-count(DISTINCT order_id) FROM events",
        "missing normalized fields": """SELECT count(*) FROM normalized
           WHERE placed IS NULL OR city IS NULL OR is_test IS NULL OR status IS NULL""",
        "unknown event": """SELECT count(*) FROM events
           WHERE status NOT IN ('DELIVERED','CANCELLED','REFUNDED')""",
        "bad refund": """SELECT count(*) FROM real_events f LEFT JOIN delivered d
           ON f.order_id=d.order_id||'-R' WHERE f.status='REFUNDED' AND
           (f.gmv>=0 OR d.order_id IS NULL OR f.customer_id<>d.customer_id OR
            f.placed<d.placed OR d.refund>d.gmv)""",
        "customer assignment": """SELECT count(*) FROM assignments a FULL JOIN customers c
           USING(customer_id) WHERE a.customer_id IS NULL OR c.customer_id IS NULL OR
           a.assigned_at<>DATE '2026-09-28' OR a.experiment_group NOT IN ('control','free_delivery')""",
        "customer or rider mismatch": """SELECT count(*) FROM delivered d
           LEFT JOIN customers c USING(customer_id) LEFT JOIN riders r USING(rider_id)
           WHERE d.city IS DISTINCT FROM c.city OR d.city IS DISTINCT FROM r.city
           OR c.signup_date>d.service_date OR d.arm IS NULL""",
        "delivery integrity": """SELECT count(*) FROM delivered WHERE
           on_time IS NULL OR gmv<=0 OR discount NOT BETWEEN 0 AND gmv OR
           delivery_fee<0 OR (band='Night' AND (NOT night_enabled OR service_date<'2026-09-28'))""",
        "fee noncompliance": """SELECT count(*) FROM launched WHERE band='Night'
           AND delivery_fee<>if(arm='control',25,0)""",
        "unpriced orders": "SELECT count(*) FROM economics WHERE cm IS NULL",
        "pricing join": "SELECT (SELECT count(*) FROM launched)-(SELECT count(*) FROM economics)",
        "store reconciliation": "SELECT abs((SELECT sum(fixed) FROM calendar)-(SELECT sum(store_cost) FROM ledger)) > 0.005",
    }
    for table, key in [
        ("customers", "customer_id"),
        ("assignments", "customer_id"),
        ("stores", "store_id"),
        ("riders", "rider_id"),
        ("rates", "hour"),
    ]:
        checks[table + " key"] = f"SELECT count(*)-count(DISTINCT {key}) FROM {table}"
    for label, sql in checks.items():
        if count(sql):
            raise ValueError(label + " failed")

    raw = count("SELECT count(*) FROM raw_orders")
    unique = count("SELECT count(*) FROM events")
    real = count("SELECT count(*) FROM real_events")
    refunds = count("SELECT count(*) FROM refunds")
    clean = count("SELECT count(*) FROM delivered")
    post = count("SELECT count(*) FROM launched")
    utc = count("SELECT count(*) FROM raw_orders WHERE source_system='legacy_pos'")
    city = count(
        "SELECT count(*) FROM raw_orders o JOIN stores s USING(store_id) WHERE o.city<>s.city"
    )
    stages = [
        (
            "Convert UTC timestamps",
            raw,
            utc,
            raw,
            "Convert Z stamps to Asia/Kolkata. Preserve app times.",
        ),
        ("Normalize cities", raw, city, raw, "Resolve 13 labels to 4 using store_id."),
        (
            "Remove duplicate IDs",
            raw,
            raw - unique,
            unique,
            "Check normalized event equality. Keep one event per ID.",
        ),
        ("Exclude tests", unique, unique - real, real, "Drop is_test before splitting by status."),
        (
            "Set refunds aside",
            real,
            refunds,
            real - refunds,
            "Strip -R. Attach absolute value to the parent order.",
        ),
        (
            "Remove cancellations",
            real - refunds,
            real - refunds - clean,
            clean,
            "Keep delivered purchases only.",
        ),
        (
            "Select launch period",
            clean,
            clean - post,
            post,
            "Start 28 Sep at 00:00 IST. Preserve full history for Q1.",
        ),
    ]
    pd.DataFrame(stages, columns=["step", "before", "affected", "after", "action"]).to_csv(
        OUT / "audit.csv", index=False
    )
    for name, query in {
        "city_map": "SELECT o.city AS raw_city,s.city,count(*) AS rows FROM raw_orders o JOIN stores s USING(store_id) GROUP BY ALL ORDER BY 2,1",
        "duplicates": "SELECT status,count(*)-count(distinct order_id) AS copies FROM raw_orders GROUP BY 1 ORDER BY 1",
        "calendar": "SELECT city,count(*) AS store_nights,countif(volume=0) AS empty_nights,sum(fixed) AS cost,min(volume) AS minimum FROM nights GROUP BY 1 ORDER BY 1",
    }.items():
        db.sql(query).df().to_csv(OUT / f"{name}.csv", index=False)

    info = {
        "exact_duplicates": "SELECT count(*) FROM (SELECT * FROM raw_orders EXCEPT ALL SELECT DISTINCT * FROM raw_orders)",
        "utc_date_change": """SELECT count(*) FROM raw_orders WHERE ends_with(created_at,'Z')
            AND left(created_at,10)::DATE<>(created_at::TIMESTAMPTZ AT TIME ZONE 'Asia/Kolkata')::DATE""",
        "utc_band_change": """SELECT count(*) FROM raw_orders WHERE ends_with(created_at,'Z')
            AND (substring(created_at,12,2)::INT<4)<>(hour(created_at::TIMESTAMPTZ AT TIME ZONE 'Asia/Kolkata')<4)""",
        "refund_band_change": """SELECT count(*) FROM real_events f JOIN delivered d
            ON f.order_id=d.order_id||'-R' WHERE (hour(f.placed)<4)<>(d.band='Night')""",
        "refund_cross_launch": """SELECT count(*) FROM real_events f JOIN delivered d
            ON f.order_id=d.order_id||'-R' WHERE f.placed>='2026-09-28' AND d.placed<'2026-09-28'""",
        "test_raw": "SELECT count(*) FROM raw_orders WHERE is_test",
        "night_repeaters": "SELECT count(*) FROM participants WHERE n>=2",
    }
    (OUT / "checks.json").write_text(json.dumps({k: count(q) for k, q in info.items()}, indent=2))


def answer_table(db):
    sql = Path("sql/answers.sql").read_text()
    answers = []
    md = [
        "# Twelve answers with executable DuckDB queries",
        "Run sql/clean.sql first. Money is INR. Q1 covers all weeks, Q10 and Q11 use raw rows. Other questions cover the launch period.",
        "| # | Question | Answer | SQL |",
        "|---|---|---|---|",
    ]
    for number, title, query in re.findall(r"-- Q(\d+) \| ([^\n]+)\n([^;]+;)", sql):
        result = db.execute(query)

        def fmt(value, number=number):
            if isinstance(value, str):
                return value
            if isinstance(value, float):
                decimals = 2 if number in ("04", "06", "07") else 4
                return f"{value:,.{decimals}f}"
            return f"{value:,}"

        values = result.fetchall()
        rows = [" · ".join(fmt(x) for x in row) for row in values]
        answer = " / ".join(rows)
        if number == "12":
            free, control, lift = values[0]
            answer = f"Free {free:.6f} · Control {control:.6f} · Lift {lift:.4f}%"
        answers.append([number, title, answer, query])
        md.append(f"| {number} | {title} | {answer} | `{' '.join(query.split())}` |")
    assert len(answers) == 12
    pd.DataFrame(answers, columns=["id", "question", "answer", "sql"]).to_csv(
        OUT / "answers.csv", index=False
    )
    (OUT / "answers.md").write_text(
        "\n\n".join(md[:2]) + "\n\n" + "\n".join(md[2:]) + "\n", encoding="utf-8"
    )


def exports(db):
    # City and band totals must be recomputed from sums, never averaged across stores.
    db.sql("""SELECT coalesce(city,'All') AS market, band,sum(orders)::INTEGER AS orders,
      sum(gmv) AS gmv,sum(net_gmv) AS net_gmv,sum(refund) AS refund,
      count(DISTINCT customer_id) AS buyers, avg(gmv) FILTER (orders=1) AS aov,
      sum(discount)/sum(orders) AS discount, sum(delivery_fee)/sum(orders) AS fee,
      sum(revenue)/sum(orders) AS revenue, sum(rider)/sum(orders) AS rider,
      sum(pack)/sum(orders) AS pack, sum(store_cost)/sum(orders) AS store_cost,
      sum(variable_cm)/sum(orders) AS before_store,sum(cm)/sum(orders) AS cm,
      sum(cm) AS total_cm,sum(adjusted_cm)/sum(orders) AS adjusted,
      sum(timely)*100/sum(orders) AS on_time, sum(refund)*100/sum(gmv) AS refund_pct
      FROM ledger GROUP BY GROUPING SETS ((city,band),(band)) ORDER BY 1,2 DESC""").df().to_csv(
        OUT / "economics.csv", index=False
    )
    db.sql("""SELECT city,band,hr,sum(orders) AS orders,sum(gmv) AS gmv,
              sum(discount) AS discount,sum(delivery_fee) AS fees,sum(revenue) AS revenue,
              sum(rider) AS rider,sum(pack) AS packaging,sum(store_cost) AS store_cost,
              sum(cm) AS contribution,sum(cm)/sum(orders) AS cm_per_order
              FROM ledger GROUP BY ALL ORDER BY 1,3""").df().to_csv(OUT / "hourly.csv", index=False)
    # Only the fields needed for cross-filtering. Replace source IDs with local surrogate keys.
    db.execute("""COPY (
      WITH keys AS (
         SELECT customer_id,row_number() OVER (ORDER BY hash(customer_id))::INTEGER AS person
         FROM assignments
      )
      SELECT city,store_id AS store,band,arm,person,
        (1+(service_date-DATE '2026-09-28')//7)::TINYINT AS week,hr::TINYINT AS hour,
        orders::TINYINT AS orders,gmv::DOUBLE AS gmv,refund::DOUBLE AS refund,
        discount::DOUBLE AS discount, delivery_fee::DOUBLE AS fee,
        revenue,rider,pack,store_cost,cm,timely::TINYINT AS timely
      FROM ledger LEFT JOIN keys USING(customer_id)
      ORDER BY city,week,band,store,hour,arm,person,gmv
    ) TO 'output/dashboard.parquet' (FORMAT PARQUET,COMPRESSION ZSTD)""")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    db = duckdb.connect()
    for filename in ["clean", "experiment"]:
        db.execute(Path(f"sql/{filename}.sql").read_text())
    audit(db)
    answer_table(db)
    exports(db)
    quick_view()
    experiment(db)
    print("Build complete. All integrity checks passed.")
