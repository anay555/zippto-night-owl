"""Shared filter and aggregation logic for the explorer and local Q&A."""

import re

import pandas as pd

LABELS = {
    "orders": "Orders",
    "gmv": "GMV",
    "aov": "AOV",
    "cm": "CM / order",
    "repeat": "Repeat rate",
    "ontime": "On time",
    "buyers": "Buyers",
    "net": "Net GMV",
    "refund": "Refund rate",
    "total": "Total CM",
}
ARM = {"control": "Control", "free_delivery": "Free delivery"}
DIMS = {
    "city": "City",
    "store": "Store",
    "band": "Hour band",
    "hour": "Hour (IST)",
    "week": "Launch week",
    "arm": "Group",
}
CITIES = ["Bengaluru", "Gurugram", "Hyderabad", "Mumbai"]


def summarize(d):
    n = d.orders.sum()
    gmv = d.gmv.sum()
    purchases = d.person.value_counts()
    return {
        "orders": n,
        "gmv": gmv,
        "aov": gmv / n,
        "cm": d.cm.sum() / n,
        "repeat": 100 * (purchases >= 2).mean(),
        "ontime": 100 * d.timely.sum() / n,
        "buyers": len(purchases),
        "net": gmv - d.refund.sum(),
        "refund": 100 * d.refund.sum() / gmv,
        "total": d.cm.sum(),
    }


def breakdown(d, dim):
    rows = []
    for key, group in d.groupby(dim, observed=True):
        if not group.orders.sum():
            continue
        if dim == "arm":
            key = ARM[key]
        elif dim == "hour":
            key = f"{key:02d}:00"
        elif dim == "week":
            key = f"W{key}"
        rows.append({dim: key, **summarize(group)})
    return pd.DataFrame(rows)


def formatted(k, v):
    if k in ("orders", "buyers"):
        return f"{v:,.0f}"
    if k in ("repeat", "ontime", "refund"):
        return f"{v:.2f}%"
    return ("−" if v < 0 else "") + f"₹{abs(v):,.2f}"


def pretty(df):
    table = df.copy()
    for col in table:
        if col in LABELS:
            table[col] = table[col].map(lambda v, col=col: formatted(col, v))
    return table.rename(columns={**LABELS, **DIMS})


def ask(data, question, previous=None):
    """A small, deterministic intent parser. User text never executes as code."""
    text = question.lower().strip().replace("-", " ")
    for alias, city in {
        "bangalore": "bengaluru",
        "blr": "bengaluru",
        "gurgaon": "gurugram",
        "bombay": "mumbai",
        "hyd": "hyderabad",
    }.items():
        text = re.sub(r"\b" + alias + r"\b", city, text)
    number = re.fullmatch(r"(?:show |sql for )?(?:question|q)\s*0?(\d{1,2})[?.]?", text)
    if number:
        n = int(number[1])
        if 1 <= n <= 12:
            row = pd.read_csv("output/answers.csv").iloc[n - 1]
            return f"**Q{n} · {row.question}**  \n{row.answer}\n\n```sql\n{row.sql}\n```", None, {}
        return "Choose Q1 through Q12.", None, {}
    if re.search(r"night (users|buyers|customers).*day|day.*night (users|buyers|customers)", text):
        groups = pd.read_csv("output/day_cohorts.csv")
        groups["night_buyer"] = groups.night_buyer.map({0: "No", 1: "Yes"})
        return (
            (
                "Across all assignments, night buyers averaged **3.439** daytime orders vs **3.437** for others. "
                "The gap in changes was −0.053 orders (95% CI −0.114 to +0.008). Customers self-select into night use."
            ),
            groups.round(4),
            {},
        )
    if "habit" in text or (
        "repeat" in text and re.search("experiment|waiver|lift|increas|effect|improve", text)
    ):
        habit = pd.read_csv("output/habit.csv")
        return (
            (
                "Across all 42,000 assignments, free delivery raised the share placing at least two night orders by **1.34 percentage points**. "
                "Activity in weeks 7–8 remained uncertain. No post-offer period was measured."
            ),
            habit.drop(columns="se").round(5),
            {},
        )
    if "break even" in text or "breakeven" in text:
        econ = pd.read_csv("output/economics.csv")
        night = econ[econ.band == "Night"].copy()
        night["Orders needed / store-night"] = 2300 / night.before_store
        night["Actual / store-night"] = 2300 / night.store_cost
        return (
            (
                "At the observed fee mix, the network needs **47.2 orders per store-night** versus 32.7 observed. "
                "Use Break-even to test fees and coverage."
            ),
            night[["market", "Actual / store-night", "Orders needed / store-night"]].round(2),
            {},
        )
    if re.search(r"\b(duplicates?|utc|16 weeks|after cleaning|all 16|test orders?)\b", text):
        audit = pd.read_csv("output/audit.csv")
        return (
            "Across 16 weeks, 102,224 raw rows used UTC. Removing 3,702 duplicates, 900 tests, 10,005 separate credits and 8,661 cancellations leaves **316,981 deliveries**.",
            audit,
            {},
        )
    if re.search(r"\b(forecast|predict|next month)\b", text):
        future = pd.read_csv("output/forecast.csv")
        if any(c.lower() in text for c in CITIES) or "day " in text:
            return "Only a network-wide night forecast is available.", None, {}
        return (
            "At the observed fee mix, expect about 14,152 night orders over four weeks. See Outlook for the backtest.",
            future,
            {},
        )
    if re.search(
        r"\b(lift|novelty|significan\w*|p value|conversion|per assigned|randomi\w+)\b", text
    ):
        effects = pd.read_csv("output/effects.csv")
        if "conversion" in text:
            return (
                "Across all assignments, conversion was 21.53% with free delivery vs 21.18% for control. The +0.35 pp effect is uncertain (95% CI −0.43 to +1.14 pp).",
                effects.iloc[[1]].round(5),
                {},
            )
        if "novelty" in text:
            return (
                "The weekly lift fell by **2.22 orders per 100 assigned users** between weeks 1–2 and 7–8. The table uses orders per user.",
                pd.read_csv("output/novelty.csv").round(5),
                {},
            )
        if "randomi" in text:
            return (
                "The 50/50 split test gives p = 0.339 and the city mix test p = 0.492. Tenure and prior buyer share differed slightly. The largest absolute standardized difference was 0.031.",
                pd.read_csv("output/balance.csv").round(4),
                {},
            )
        return (
            (
                "Full experiment only · Free delivery raised night orders per assigned user by 14.85% "
                "(95% CI 10.09% to 19.83%). The gap faded by weeks 7–8. "
                "The comparison includes all 42,000 assignments."
            ),
            effects.round(5),
            {},
        )
    if (
        re.search(r"\b(profit|revenue|discount|rider|packaging|costs?)\b", text)
        and "profit" not in text
    ):
        return (
            "Use the Explorer cost breakdown for fees, discounts, revenue and operating costs.",
            None,
            {},
        )
    follow = bool(re.match(r"^(and |what about|how about|same |now |by |compare (by )?\w+$)", text))
    context = dict(previous or {}) if follow else {}
    patterns = [
        ("net", r"net gmv|net sales"),
        ("aov", r"\baov\b|average (order|basket)"),
        ("repeat", r"repeat|retention"),
        ("ontime", r"on ?time|within promise"),
        ("refund", r"refund"),
        ("total", r"total (cm|margin|contribution|profit)|total loss"),
        ("cm", r"margin|\bcm\b|profita?\w*|loss|contribution|losing|making money"),
        ("gmv", r"gmv|sales"),
        ("buyers", r"customer|buyer|user"),
        ("orders", r"order|demand|volume|deliveries"),
    ]
    metric = next((k for k, p in patterns if re.search(p, text)), context.get("metric"))
    if not metric and re.search(r"worst|best", text):
        metric = "cm"
    if not metric or re.search(
        r"\b(202[0-9]|before launch|pre launch|yesterday|today|last month)\b", text
    ):
        return (
            (
                "Try a launch-period question such as “Night CM by city” or “Week 3 AOV in Mumbai”. "
                "Ask for one metric at a time. The data covers launch weeks 1–8."
            ),
            None,
            {},
        )
    context["metric"] = metric
    filters = dict(context.get("filters", {}))
    if "all cities" in text:
        filters.pop("city", None)
    cities = [city for city in CITIES if city.lower() in text]
    if cities:
        filters["city"] = cities
    store_ids = re.findall(r"\bs[a-z]{3}\d{2}\b", text)
    if store_ids:
        filters["store"] = [s.upper() for s in store_ids]
    if re.search(r"\b(delhi|chennai|kolkata|pune|noida|jaipur)\b", text):
        return "That city is outside the four launch markets.", None, {}
    periods = [b for b in ("Day", "Night") if re.search(r"\b" + b.lower() + r"(?:s|time)?\b", text)]
    if periods:
        filters["band"] = periods
    if "all hours" in text or "both bands" in text:
        filters.pop("band", None)
        filters.pop("hour", None)
    hour_match = re.search(r"\b(\d{1,2})(?::00)?\s*(am|pm)\b", text)
    if hour_match:
        hour = int(hour_match[1])
        if not 1 <= hour <= 12 or len(re.findall(r"\d\s*(?:am|pm)\b", text)) > 1:
            return "Choose a single hour, for example 1 am or 10 pm.", None, {}
        filters["hour"] = [hour % 12 + (12 if hour_match[2] == "pm" else 0)]
    arms = [
        a
        for a, p in [("control", "control"), ("free_delivery", "free|waive")]
        if re.search(p, text)
    ]
    if arms:
        filters["arm"] = arms
    weeks = [int(w) for w in re.findall(r"\b(?:week|w)\s*(\d+)", text)]
    if weeks:
        if any(w not in range(1, 9) for w in weeks):
            return "Choose a launch week from 1 to 8.", None, {}
        filters["week"] = weeks
    if "all weeks" in text:
        filters.pop("week", None)
    if metric == "orders" and re.search(r"share|percent|proportion|fraction|%", text):
        filters.pop("band", None)
        dim = "band"
        d = data
        for k, values in filters.items():
            d = d[d[k].isin(values)]
        if not d.orders.sum():
            return "No deliveries match those filters.", None, {}
        totals = d.groupby("band").orders.sum()
        shares = totals * 100 / totals.sum()
        scope = (
            " · ".join(k + " = " + ", ".join(map(str, v)) for k, v in filters.items())
            or "All launch deliveries"
        )
        return (
            f"Night share is **{shares.get('Night', 0):.4f}%** of {int(totals.sum()):,} orders. {scope}",
            shares.rename("Share (%)").round(4).reset_index(),
            {},
        )
    context["filters"] = filters
    dim = next(
        (
            k
            for k, p in [
                ("city", "cities|city|market"),
                ("store", "stores?"),
                ("week", "weeks?|weekly"),
                ("hour", "hourly|by hour(?! band)"),
                ("arm", "group|arm"),
                ("band", "band"),
            ]
            if re.search(p, text)
            and (k != "week" or re.search("weekly|by week|weeks|each week|per week", text))
        ),
        None,
    )
    if not dim:
        dim = next((k for k, values in filters.items() if len(values) > 1), context.get("dim"))
    context["dim"] = dim
    d = data
    labels = []
    for k, values in filters.items():
        d = d[d[k].isin(values)]
        labels.append(DIMS[k] + " = " + ", ".join(str(ARM.get(v, v)) for v in values))
    if not d.orders.sum():
        return "No deliveries match those filters.", None, context
    scope = " · ".join(labels) or "All launch deliveries"
    answer = f"{LABELS[metric]} is **{formatted(metric, summarize(d)[metric])}** across {len(d):,} orders.  \n{scope}"
    table = None
    if dim:
        table = breakdown(d, dim)[[dim, metric]]
        ranked = bool(
            re.search(r"lowest|worst|least|negative|most|highest|best|fewest|top |bottom ", text)
        )
        if dim not in ["week", "hour"] or ranked:
            ascending = bool(re.search("lowest|least|fewest|negative|bottom |most loss", text))
            if "best" in text or "worst" in text:
                ascending = ("worst" in text) != (metric == "refund")
            table = table.sort_values(metric, ascending=ascending)
            if ranked and len(table) > 1:
                first = table.iloc[0]
                answer = (
                    f"**{first[dim]}** ranks first for this request at **{formatted(metric, first[metric])}**.  \n"
                    + answer
                )
        table = pretty(table)
    return answer, table, context
