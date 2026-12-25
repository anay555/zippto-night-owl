"""Independent pandas reconciliation on the source CSVs and saved dashboard data."""

import json
from pathlib import Path

import numpy as np
import pandas as pd

from scenarios import network_interval, scenario

root = Path("raw")
orders = pd.read_csv(root / "orders.csv")
assert len(orders) == 340249
assert orders.source_system.eq("legacy_pos").sum() == 102224
assert orders.duplicated("order_id").sum() == 3702
o = orders.drop_duplicates("order_id").copy()
o = o.loc[~o.is_test].copy()
utc = o.created_at.str.endswith("Z")
# Alternate conversion: strip UTC marker, then explicitly add India's fixed offset.
o["local"] = pd.to_datetime(o.created_at.str.rstrip("Z"), format="mixed") + pd.to_timedelta(
    utc.astype(int) * 330, unit="min"
)
refund = -o.loc[o.status.eq("REFUNDED")].set_index("order_id").gmv
refund.index = refund.index.str.removesuffix("-R")
d = o.loc[o.status.eq("DELIVERED")].copy()
assert len(d) == 316981 and refund.index.isin(d.order_id).all()
d["refund"] = d.order_id.map(refund).fillna(0)
d = d.loc[d.local >= "2026-09-28"].copy()
s = pd.read_csv(root / "stores.csv").set_index("store_id")
d["city"] = d.store_id.map(s.city)
d["night"] = d.local.dt.hour < 4
assert len(d) == 173726 and d.night.sum() == 29343
assert np.isclose(d.night.mean() * 100, 16.8904, atol=0.00005, rtol=0)
net = (d.gmv - d.refund).groupby(d.city).sum().sort_values(ascending=False)
assert net.index.tolist() == ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
np.testing.assert_allclose(
    net, [32123771.74, 29164027.49, 17017372.66, 16815852.52], atol=0.005, rtol=0
)
rates = pd.read_csv(root / "cost_rider_by_hour.csv").set_index("hour")
cost = json.loads((root / "cost_sheet.json").read_text())
d["variable"] = (
    (d.gmv - d.discount) * cost["gross_margin_on_goods"]
    + d.delivery_fee
    - (d.local.dt.hour.map(rates.rider_cost_per_order) + cost["packaging_cost_per_order"])
)
d["ontime"] = d.delivered_minutes <= d.promised_minutes
fixed = (
    s.groupby("city").night_enabled.sum() * 56 * cost["night_store_cost_per_store_per_night_inr"]
)
expected = pd.read_csv("output/economics.csv").set_index(["market", "band"])
for (city, night), g in d.groupby(["city", "night"]):
    row = expected.loc[(city, "Night" if night else "Day")]
    total = g.variable.sum() - (fixed[city] if night else 0)
    np.testing.assert_allclose(
        [row.orders, row.aov, row.on_time, row.refund_pct, row.cm, row.total_cm],
        [
            len(g),
            g.gmv.mean(),
            100 * g.ontime.mean(),
            100 * g.refund.sum() / g.gmv.sum(),
            total / len(g),
            total,
        ],
        atol=0.00001,
        rtol=0,
    )
n = d.loc[d.night]
assert expected.xs("Night", level=1).cm.idxmin() == "Hyderabad"
assert round((n.customer_id.value_counts() >= 2).mean() * 100, 4) == 85.7159
a = pd.read_csv(root / "experiment_assignment.csv").set_index("customer_id")
a["orders"] = n.customer_id.value_counts().reindex(a.index, fill_value=0)
freq = a.groupby("experiment_group").orders.mean()
assert round(100 * (freq.free_delivery / freq.control - 1), 4) == 14.855
weekly = n.groupby((n.local.dt.normalize() - pd.Timestamp("2026-09-28")).dt.days // 7).size()
np.testing.assert_array_equal(weekly, pd.read_csv("output/weeks.csv").orders)
fact = pd.read_parquet("output/dashboard.parquet")
assert fact.orders.sum() == len(d)
np.testing.assert_allclose(fact.store_cost.sum(), fixed.sum(), rtol=0, atol=0.005)
assert fact.person.nunique() == d.customer_id.nunique()
answers = pd.read_csv("output/answers.csv").set_index("id")
assert len(answers) == 12
assert answers.loc[1, "answer"] == "316,981"
for pos, (city, amount) in enumerate(net.items(), 1):
    assert f"{pos} · {city} · {amount:,.2f}" in answers.loc[2, "answer"]
assert answers.loc[3, "answer"] == f"{100 * len(n) / len(d):.4f}"
for night, grp in d.groupby("night"):
    label = "Night" if night else "Day"
    cm = (grp.variable.sum() - (fixed.sum() if night else 0)) / len(grp)
    assert f"{label} · {grp.gmv.mean():.2f}" in answers.loc[4, "answer"]
    assert f"{label} · {100 * grp.ontime.mean():.4f}" in answers.loc[5, "answer"]
    assert f"{label} · {cm:.2f}" in answers.loc[6, "answer"]
    assert f"{label} · {100 * grp.refund.sum() / grp.gmv.sum():.4f}" in answers.loc[9, "answer"]
city_cm = (n.groupby("city").variable.sum() - fixed) / n.groupby("city").size()
assert answers.loc[7, "answer"] == f"{city_cm.idxmin()} · {city_cm.min():.2f}"
assert answers.loc[8, "answer"] == f"{100 * (n.customer_id.value_counts() >= 2).mean():.4f}"
assert answers.loc[10, "answer"] == f"{orders.duplicated('order_id').sum():,}"
assert answers.loc[11, "answer"] == f"{orders.source_system.eq('legacy_pos').sum():,}"
assert (
    answers.loc[12, "answer"]
    == f"Free {freq.free_delivery:.6f} · Control {freq.control:.6f} · Lift {100 * (freq.free_delivery / freq.control - 1):.4f}%"
)

# Reconcile the two decision metrics against customer aggregates from pandas.
a["variable"] = n.groupby("customer_id").variable.sum().reindex(a.index, fill_value=0)
effects = pd.read_csv("output/effects.csv").set_index("metric")
for column, label in [
    ("orders", "Night orders / assigned user"),
    ("variable", "Variable CM / assigned (INR)"),
]:
    arms = a.groupby("experiment_group")[column]
    delta = arms.mean()["free_delivery"] - arms.mean()["control"]
    se = np.linalg.norm(arms.sem())
    np.testing.assert_allclose(
        effects.loc[label, ["effect", "low", "high"]].to_numpy(float),
        [delta, delta - 1.96 * se, delta + 1.96 * se],
        rtol=1e-8,
    )
week_number = (n.local.dt.normalize() - pd.Timestamp("2026-09-28")).dt.days // 7
distinct_weeks = week_number.groupby(n.customer_id).nunique().reindex(a.index, fill_value=0)
late = week_number.groupby(n.customer_id).max().reindex(a.index, fill_value=-1)
habit = pd.read_csv("output/habit.csv")
for i, event in enumerate([a.orders >= 2, distinct_weeks >= 2, late >= 6]):
    shares = event.groupby(a.experiment_group).mean() * 100
    np.testing.assert_allclose(
        habit.loc[i, ["control", "free"]].to_numpy(float), [shares.control, shares.free_delivery]
    )
customers = pd.read_csv(root / "customers.csv").set_index("customer_id")
a["city"] = customers.city
paid = a[a.experiment_group == "control"].groupby("city").variable.mean()
projection = (paid * a.city.value_counts() - fixed).sum()
assert round(projection) == -368029

# Directly price each customer's adjusted margin, independently of the covariance formula.
inputs = pd.read_csv("output/pricing.csv")
for extra in [0, 5, 20]:
    modeled = scenario(inputs, "control", 2, 90, extra)
    errors = []
    for market, users in a[a.experiment_group == "control"].groupby("city"):
        pilot = market in ("Gurugram", "Hyderabad")
        margins = (users.variable - users.orders * extra) * 0.9 if pilot else users.variable
        weight = (a.city == market).sum()
        expected = margins.mean() * weight - 2300 * 56 * (2 if pilot else 4)
        np.testing.assert_allclose(modeled.loc[market, "cm"], expected)
        errors.append(margins.sem() * weight)
    bounds = modeled.cm.sum() + np.array([-1, 1]) * 1.96 * np.linalg.norm(errors)
    np.testing.assert_allclose(network_interval(modeled), bounds)
print(
    "Pandas cross-check passed for 12 answers, weekly demand, dashboard, repeat effects and paid scenario."
)
