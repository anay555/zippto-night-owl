"""Run with python -m streamlit run app.py from the project root."""

import sys
from base64 import b64encode
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from metrics import (
    ARM,
    CITIES,
    DIMS,
    LABELS,
    ask,
    breakdown,
    formatted,
    pretty,
    summarize,
)
from scenarios import PILOT, POLICIES, network_interval, scenario

st.set_page_config(page_title="Zippto · Night Owl", page_icon="🌙", layout="wide")
st.html(Path("style.css"))
OUT = Path("output")
IN_BROWSER = sys.platform == "emscripten"
TEAL, INK, LOSS, GOLD = "#09796d", "#173941", "#cb563f", "#d8a33e"
DATES = pd.date_range("2026-09-28", periods=8, freq="7D")
WEEKS = {
    i + 1: f"W{i + 1}  ·  {d:%d %b} – {d + pd.Timedelta(days=6):%d %b}" for i, d in enumerate(DATES)
}


@st.cache_resource
def data():
    return pd.read_parquet(OUT / "dashboard.parquet")


def read(name):
    return pd.read_csv(OUT / (name + ".csv"))


def download(label, content, filename, mime):
    """Streamlit's media endpoint is unavailable on static hosting."""
    if not IN_BROWSER:
        st.download_button(label, content, filename, mime)
        return
    payload = content.encode("utf-8") if isinstance(content, str) else content
    encoded = b64encode(payload).decode("ascii")
    st.html(
        f'<button class="file-action" data-file="{filename}" '
        f'data-mime="{mime}" data-content="{encoded}">{label}</button>'
    )


def heading(title, detail):
    st.html(f'<div class="head"><b>{title}</b><span>{detail}</span></div>')


def note(message):
    st.html(f'<div class="note">{message}</div>')


def panel(title, sub=""):
    st.html(f'<div class="panel-title">{title}</div><div class="subtext">{sub}</div>')


def cards(items):
    blocks = []
    for name, value, caption, focus in items:
        style = "focus" if focus else ""
        sign = "loss" if value.startswith("−") else ""
        blocks.append(
            f'<div class="kpi {style}"><div class="label">{name}</div>'
            f'<div class="number {sign}">{value}</div><small>{caption}</small></div>'
        )
    st.html('<div class="kpis">' + "".join(blocks) + "</div>")


def plot(fig, height=265):
    fig.update_layout(
        height=height,
        margin={"l": 12, "r": 18, "b": 25, "t": 15},
        font={"family": "Arial, sans-serif", "size": 13, "color": "#486065"},
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        hoverlabel={"bgcolor": "white"},
        legend={"orientation": "h", "yanchor": "bottom", "y": 1.02, "x": 0},
        dragmode=False,
    )
    fig.update_xaxes(showgrid=False, tickfont_size=12, fixedrange=True, automargin=True)
    fig.update_yaxes(gridcolor="#e9efeb", zerolinecolor="#afbfba", fixedrange=True, automargin=True)
    st.plotly_chart(fig, theme=None, config={"displayModeBar": False, "scrollZoom": False})


def line(x, y, name, color=TEAL, **kwargs):
    return go.Scatter(
        x=x,
        y=y,
        name=name,
        line={"width": 3, "color": color},
        mode="lines+markers",
        marker={"size": 8, "color": color, "line": {"width": 1.5, "color": "white"}},
        **kwargs,
    )


def table(df):
    st.dataframe(df, hide_index=True, width="stretch")


def reset():
    for k in ["city", "band", "week", "group", "drill", "dstore", "dcity", "metric"]:
        st.session_state.pop(k, None)


def explorer():
    heading("Delivery performance", "28 Sep – 22 Nov 2026  ·  8 weeks since launch  ·  IST")
    c, b, w, a, r = st.columns([1.1, 1, 1.35, 1.1, 0.53], vertical_alignment="bottom")
    city = c.selectbox("City", ["All cities", *CITIES], key="city")
    band = b.selectbox("Hour band", ["Night", "Day", "Both bands"], key="band")
    week = w.selectbox(
        "Launch week", list(range(9)), format_func=lambda i: WEEKS.get(i, "All weeks"), key="week"
    )
    arm = a.selectbox(
        "Experiment group", ["All groups", *ARM], format_func=lambda k: ARM.get(k, k), key="group"
    )
    r.button("Reset", on_click=reset, width="stretch")
    d = data()
    for field, value, skip in [
        ("city", city, "All cities"),
        ("band", band, "Both bands"),
        ("week", week, 0),
        ("arm", arm, "All groups"),
    ]:
        if value != skip:
            d = d[d[field] == value]
    m = summarize(d)
    if city == "All cities" and band == "Night" and not week and arm == "All groups":
        note(
            "<b>Every city lost money at night.</b> The ₹25 fee alone is unlikely to close the gap. "
            "Open <b>Break-even</b> to test how many orders the smaller network would need to keep."
        )
    gmv = m["gmv"]
    compact = f"₹{gmv / 1e6:.2f}M" if gmv >= 1e6 else formatted("gmv", gmv)
    cards(
        [
            ("Orders", formatted("orders", m["orders"]), f"{m['buyers']:,} buyers", False),
            ("Gross GMV", compact, f"{m['refund']:.2f}% refunded", False),
            ("Average order", formatted("aov", m["aov"]), "Gross basket value", False),
            ("CM / order", formatted("cm", m["cm"]), "After store costs", True),
            ("Repeat rate", formatted("repeat", m["repeat"]), "2+ orders in view", False),
            ("On time", formatted("ontime", m["ontime"]), "Within promise", False),
        ]
    )
    left, right = st.columns([1.3, 1], gap="medium")
    with left.container(border=True):
        x, y = st.columns([1.2, 1], vertical_alignment="center")
        with x:
            panel(
                "Order hours" if week else "Weekly trend",
                "By placement time · IST" if week else "Monday to Sunday",
            )
        metric = y.selectbox(
            "Trend metric",
            list(LABELS),
            format_func=LABELS.get,
            label_visibility="collapsed",
            key="metric",
        )
        dim = "hour" if week else "week"
        trend = breakdown(d, dim)
        ticks = trend[dim].tolist()
        values = trend[metric]
        fig = go.Figure(
            line(
                ticks,
                values,
                LABELS[metric],
                customdata=[formatted(metric, v) for v in values],
                hovertemplate="%{x} · %{customdata}<extra></extra>",
            )
        )
        if values.min() > 0:
            fig.update_traces(fill="tozeroy", fillcolor="rgba(14,137,117,.09)")
        pad = max((values.max() - values.min()) * 0.32, abs(values.mean()) * 0.035, 0.1)
        fig.update_yaxes(
            range=[values.min() - pad, values.max() + pad],
            nticks=5,
            tickformat=",.2f" if metric in ["cm", "aov", "repeat", "refund", "ontime"] else ",.0f",
        )
        fig.update_xaxes(type="category", nticks=9, range=[-0.16, len(ticks) - 0.84])
        plot(fig, 242)
    with right.container(border=True):
        dim = "store" if city != "All cities" else "city"
        panel(f"Contribution by {dim}", "Rupees per delivered order · after store costs")
        areas = breakdown(d, dim).sort_values("cm")
        fig = go.Figure(
            go.Bar(
                y=areas[dim],
                x=areas.cm,
                orientation="h",
                width=0.5,
                marker_color=[LOSS if v < 0 else TEAL for v in areas.cm],
                text=[formatted("cm", v) for v in areas.cm],
                textposition="outside",
                textfont={"size": 13, "color": INK},
                cliponaxis=False,
                hovertemplate="%{y} · %{text}<extra></extra>",
            )
        )
        span = max(1, abs(areas.cm).max())
        fig.update_xaxes(
            range=[min(0, areas.cm.min()) - 0.34 * span, max(0, areas.cm.max()) + 0.34 * span],
            showticklabels=False,
            zeroline=True,
            zerolinecolor="#9aadaa",
        )
        fig.update_yaxes(showgrid=False, type="category")
        plot(fig, 252)
    total = formatted("total", m["total"])
    note(
        f"<b>{total} contribution</b> on {formatted('gmv', gmv)} gross GMV. "
        f"Each order generates {formatted('cm', (d.cm + d.store_cost).sum() / len(d))} before store costs. "
        f"Store allocation uses {formatted('cm', d.store_cost.sum() / len(d))} per order."
    )
    with st.container(border=True):
        panel(
            "Drill into deliveries",
            "Narrow the table by market and store. The summary above keeps its filters.",
        )
        c1, c2, c3 = st.columns(3)
        subcity = c1.selectbox("Market", ["All in view", *sorted(d.city.unique())], key="dcity")
        sub = d if subcity == "All in view" else d[d.city == subcity]
        store = c2.selectbox("Store", ["All in view", *sorted(sub.store.unique())], key="dstore")
        sub = sub if store == "All in view" else sub[sub.store == store]
        dim = c3.selectbox(
            "Break down by",
            ["store", "hour", "week", "arm", "band", "city"],
            format_func=DIMS.get,
            key="drill",
        )
        result = breakdown(sub, dim)
        table(pretty(result))
        download(
            "Download breakdown",
            result.round(5).to_csv(index=False),
            "zippto-breakdown.csv",
            "text/csv",
        )
    with st.expander("How the numbers add up", expanded=False):
        panel("Selected orders · cost build-up")
        base = pd.Series(
            {
                "GMV": gmv,
                "Discounts": d.discount.sum(),
                "Goods margin": 0.22 * (gmv - d.discount.sum()),
                "Delivery fees": d.fee.sum(),
                "Net revenue": d.revenue.sum(),
                "Rider": d.rider.sum(),
                "Packaging": d.pack.sum(),
                "Store": d.store_cost.sum(),
                "Contribution": m["total"],
            }
        )
        table(
            pd.DataFrame(
                {
                    "Component": base.index,
                    "Total": [formatted("gmv", x) for x in base],
                    "Per order": [formatted("gmv", x / len(d)) for x in base],
                }
            )
        )
        st.write(
            "Night runs from 00:00 to just before 04:00 IST. Other times are day. Repeat divides buyers with at least two selected orders by all buyers in view. On time includes delivery exactly at the promise."
        )
        st.write(
            "The cost sheet uses 22% × (GMV − discounts) + fees. Subtract hourly rider cost, ₹7 packaging and ₹2,300 per enabled store-night across that store’s orders. Store costs are allocated before filtering. Refunds reduce net GMV. The report also models refunds reducing goods margin."
        )


def experiment():
    heading(
        "The delivery fee experiment", "Full study  ·  42,000 assignments  ·  Free delivery vs ₹25"
    )
    note(
        "<b>Free delivery raised order frequency by 14.85%.</b> The 95% interval spans 10.09% to 19.83%. "
        "Each assigned customer generated ₹12.48 less night contribution before fixed costs."
    )
    weeks = read("weeks")
    l, r = st.columns([1.35, 1])
    with l.container(border=True):
        panel(
            "The gap closed by week eight",
            "Night orders per 100 assigned users, including non-buyers",
        )
        chart = go.Figure()
        for col, label, color in [("free", "Free delivery", TEAL), ("control", "Control", GOLD)]:
            chart.add_trace(
                line(weeks.metric, 100 * weeks[col], label, color, hovertemplate="%{x} · %{y:.2f}")
            )
        plot(chart, 280)
    with r.container(border=True):
        panel("Early vs late", "Treatment effect per 100 assigned users per week")
        ch = read("novelty")
        for i, row in ch.iterrows():
            st.markdown(
                f"**{row.metric}** &nbsp; {100 * row.effect:+.2f}  \n95% CI [{100 * row.low:+.2f}, {100 * row.high:+.2f}]"
            )
        st.caption(
            "The same users contribute to both periods. The decline is consistent with a novelty effect."
        )
    with st.container(border=True):
        panel(
            "Estimated effects", "Free minus control · two-sided tests · 95% confidence intervals"
        )
        ef = read("effects")
        ef["p"] = ef.p.map(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}")
        table(ef.drop(columns="se").round(4))
        st.caption(
            "The main metric is night orders per assigned user. Conversion means at least one night delivery. pp = percentage points. Buyer frequency and order-level ratios depend on who bought. Shared store costs can shift between arms."
        )
    with st.container(border=True):
        panel(
            "Did free delivery build a habit?", "All assigned users · effects in percentage points"
        )
        habit = read("habit")
        table(
            pd.DataFrame(
                {
                    "Night outcome": habit.metric,
                    "Control": habit.control.map("{:.2f}%".format),
                    "Free delivery": habit.free.map("{:.2f}%".format),
                    "Effect": habit.effect.map("{:+.2f} pp".format),
                    "95% CI": [f"[{r.low:+.2f}, {r.high:+.2f}]" for r in habit.itertuples()],
                    "Holm p": habit.holm_p.map(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}"),
                }
            )
        )
        st.write(
            "Repeat buying increased during the offer, even when we require orders in two separate weeks. "
            "The late activity estimate includes zero. No post-offer period was observed."
        )
        st.caption(
            "The Explorer’s 85.72% repeat rate uses night buyers only. Here, non-buyers count as zero. "
            "These three exploratory tests use Holm-adjusted p-values and individual 95% intervals."
        )
    with st.expander("Check randomization and uncertainty"):
        table(read("arms").round(4))
        table(read("balance").round(4))
        st.write(
            "The 50/50 split check gives p = 0.339 and the city mix check gives p = 0.492. Tenure and prior buyer share differ slightly. Adjusting for tenure, baseline activity and city still gives +0.0969 night orders per customer."
        )
        st.write(
            "Customer-level normal intervals use linearized ratios and log relative lift. Other endpoints are exploratory. No delivery-fee violations were found. The fee test cannot identify the effect of launching night delivery itself."
        )
        table(weeks.round(5))


def breakeven():
    heading(
        "Can a smaller network break even?",
        "Eight weeks  ·  42,000 assigned users  ·  Scenario analysis",
    )
    inputs = read("pricing")
    actual = scenario(inputs, "observed")
    full = scenario(inputs, "control")
    note(
        f"<b>Charging ₹25 everywhere still leaves a projected ₹{abs(full.cm.sum()):,.0f} loss.</b> "
        "Test a smaller footprint in Gurugram and Hyderabad. The experiment randomized fees only."
    )
    with st.container(border=True):
        panel(
            "Set a night delivery policy",
            "Pricing applies to all cities. Coverage and rider assumptions only affect the two pilot cities.",
        )
        c1, c2, c3, c4 = st.columns([1, 1, 1.15, 1.15])
        policy = c1.selectbox(
            "Delivery fee", list(POLICIES), format_func=POLICIES.get, key="policy"
        )
        stores = c2.selectbox("Stores per pilot city", [4, 3, 2, 1], index=2, key="footprint")
        retained = c3.slider(
            "Demand kept after cuts", 0, 100, 90, 1, format="%d%%", disabled=stores == 4, key="keep"
        )
        rider = c4.slider(
            "Extra rider cost / order", 0, 20, 0, 1, format="₹%d", disabled=stores == 4, key="rider"
        )
        price = scenario(inputs, policy)
        result = scenario(inputs, policy, stores, retained, rider)
        total = result.cm.sum()
        delta = total - actual.cm.sum()
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Observed contribution", f"−₹{abs(actual.cm.sum()):,.0f}")
        c2.metric("Scenario contribution", f"₹{total:,.0f}", f"₹{delta:+,.0f} vs observed")
        c3.metric("Projected orders", f"{result.orders.sum():,.0f}")
        c4.metric("Enabled stores", int(result.open.sum()))
        low, high = network_interval(result)
        if policy == "observed" and stores == 4:
            st.caption(
                "This is the realized eight-week result. Change the fee or footprint to explore modeled outcomes."
            )
        else:
            direction = (
                "includes a loss and a gain"
                if low <= 0 <= high
                else ("is above zero" if low > 0 else "is below zero")
            )
            st.markdown(
                f"**95% interval for mean network contribution** &nbsp; {rupees(low)} to {rupees(high)}. The interval {direction}."
            )
            st.caption(
                "Only customer sampling uncertainty is included. The sliders set demand retention and rider costs. Actual operating conditions may differ."
            )
    l, r = st.columns([1.4, 1])
    with l.container(border=True):
        panel("How the result changes", "Eight-week contribution · thousands of rupees")
        rows = [
            actual.cm.sum(),
            price.cm.sum() - actual.cm.sum(),
            price.fixed.sum() - result.fixed.sum(),
            (result.orders - result.volume).mul(price.variable / price.volume).sum(),
            -(price.variable - result.variable).mul(result.kept).sum(),
            total,
        ]
        chart = go.Figure(
            go.Waterfall(
                x=[
                    "Actual",
                    "Fee policy",
                    "Store savings",
                    "Lost orders",
                    "Rider uplift",
                    "Scenario",
                ],
                y=[v / 1000 for v in rows],
                measure=["absolute"] + ["relative"] * 4 + ["total"],
                text=[f"{v / 1000:+,.1f}" if abs(v) > 0.01 else "0" for v in rows],
                textposition="outside",
                decreasing={"marker": {"color": LOSS}},
                increasing={"marker": {"color": TEAL}},
                totals={"marker": {"color": INK}},
                connector={"line": {"color": "#95aca7"}},
                hovertemplate="%{x} · ₹%{text}k<extra></extra>",
            )
        )
        chart.update_xaxes(tickangle=-20)
        chart.update_yaxes(tickformat=",.0f")
        plot(chart, 295)
    with r.container(border=True):
        panel("What must hold?", "Minimum share of local demand needed to cover costs")
        for market in PILOT:
            row = result.loc[market]
            st.markdown(f"**{market}** &nbsp; {row.min_retained:.1f}% required")
            st.caption(
                f"{row.density:.1f} projected orders per store-night · {formatted('cm', row.cm)} contribution"
            )
        st.write(
            "Above 100% means the city needs extra demand or lower costs. A positive network result can hide a city loss."
        )
    if policy != "observed" or stores != 4:
        show_intervals(result)
    panel(
        "City economics",
        "The baseline for demand retention is each city’s projected volume under the selected fee.",
    )
    comparison = pd.DataFrame(
        {
            "City": result.index,
            "Stores": result.open,
            "Orders": result.orders.round().astype(int),
            "Orders / store-night": result.density.round(1),
            "Break-even share": result.min_retained.map("{:.1f}%".format),
            "Actual CM": actual.cm.round(2),
            "Fee only CM": price.cm.round(2),
            "Scenario CM": result.cm.round(2),
        }
    ).reset_index(drop=True)
    table(comparison)
    download(
        "Download scenario",
        comparison.assign(
            policy=POLICIES[policy],
            demand_kept_pct=result.kept.to_numpy() * 100,
            extra_rider_inr=[rider if m in PILOT and stores < 4 else 0 for m in result.index],
            modeled_mean_low=(result.cm - result.half_width).round(2).to_numpy(),
            modeled_mean_high=(result.cm + result.half_width).round(2).to_numpy(),
        ).to_csv(index=False),
        "zippto-scenario.csv",
        "text/csv",
    )
    with st.expander("Reproduce the calculation and design a pilot"):
        st.write(
            "Multiply each city’s assigned population by its selected arm’s orders and pre-store contribution per user. The observed mix uses the actual arm counts. Apply the assumed demand retention after any store cuts, deduct extra rider cost on retained orders, then subtract ₹2,300 per active store-night."
        )
        st.write(
            "Break-even share = fixed bill ÷ projected pre-store contribution at full local demand, including the modeled rider increase. The model holds basket mix and service capacity fixed. It cannot predict rerouting, congestion or lost customers."
        )
        st.write(
            "For each assigned customer, subtract the rider increase times their number of orders from pre-store contribution. Compute the variance of that amount within each city and assignment group, including non-buyers. Scale the variance of each group mean by the square of the modeled customer count and retention fraction. Add independent group variances, then use ±1.96 standard errors. Shared city shocks, rerouting and changes in customer behavior can widen uncertainty."
        )
        st.write(
            "Test two vs four enabled stores in randomized city-night blocks balanced by weekday. Charge ₹25 in both conditions. Compare total city-night contribution, including zero-order nights. Monitor rejected orders, refunds and on-time rates. Check for carryover between nights before scaling."
        )
        table(inputs.round(4))
        st.code(Path("sql/experiment.sql").read_text(), language="sql")


def rupees(x):
    return ("−" if x < 0 else "") + f"₹{abs(x):,.0f}"


def show_intervals(result):
    with st.container(border=True):
        panel(
            "Which cities could still lose money?",
            "Estimated eight-week contribution · individual 95% intervals under the selected assumptions",
        )
        chart_col, text_col = st.columns([1.45, 1])
        with chart_col:
            chart = go.Figure()
            for city, row in result.iterrows():
                lo, hi = row.cm - row.half_width, row.cm + row.half_width
                colour = TEAL if lo > 0 else LOSS if hi < 0 else "#aa7213"
                chart.add_trace(
                    go.Scatter(
                        x=[row.cm],
                        y=[city],
                        mode="markers",
                        marker={"size": 11, "color": colour},
                        error_x={
                            "type": "data",
                            "array": [row.half_width],
                            "color": colour,
                            "thickness": 2.3,
                        },
                        hovertemplate=f"{city} · {rupees(row.cm)}<br>{rupees(lo)} to {rupees(hi)}<extra></extra>",
                        showlegend=False,
                    )
                )
            chart.add_vline(x=0, line_color=INK, line_dash="dot", line_width=1)
            chart.update_xaxes(tickformat="~s", tickprefix="₹", nticks=5, zeroline=False)
            chart.update_yaxes(showgrid=False, autorange="reversed")
            plot(chart, 216)
        with text_col:
            for city, row in result.iterrows():
                lo, hi = row.cm - row.half_width, row.cm + row.half_width
                status = "Above zero" if lo > 0 else "Below zero" if hi < 0 else "Crosses zero"
                st.markdown(f"**{city}** · {status}  \n{rupees(lo)} to {rupees(hi)}")
        st.caption(
            "The dotted line marks break-even. An interval crossing zero leaves the sign uncertain. Coverage was never randomized, so validate it in a pilot."
        )


def outlook():
    heading("Demand outlook", "Network forecast  ·  As of 22 Nov 2026")
    note(
        "<b>Plan for 14,152 night orders over the next four weeks</b> if the observed offer and store footprint continue. A change in pricing needs a new forecast."
    )
    past = read("weeks")
    future = read("forecast")
    w = ["W8", "W9", "W10", "W11", "W12"]
    with st.container(border=True):
        panel("Night orders per week", "Shaded area shows a rough weekly planning range")
        fig = go.Figure(line(past.metric, past.orders, "Observed"))
        fig.add_trace(
            go.Scatter(
                x=w[1:],
                y=future.high,
                mode="lines",
                line_width=0,
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig.add_trace(
            go.Scatter(
                x=w[1:],
                y=future.low,
                mode="lines",
                line_width=0,
                fill="tonexty",
                fillcolor="rgba(216,163,62,.17)",
                showlegend=False,
                hoverinfo="skip",
            )
        )
        fig.add_trace(line(w, [past.orders.iloc[-1], *future.forecast], "Forecast", GOLD))
        plot(fig, 318)
    l, r = st.columns(2)
    with l.container(border=True):
        panel("Four-week plan", "Monday start dates · orders")
        table(future.round(0))
    with r.container(border=True):
        panel("Rolling backtest", "Window in weeks · errors in orders")
        table(read("backtest").round(2))
        st.caption(
            "Predict weeks 5–8 using prior data only. The last observed week has the lowest mean absolute error. Four tests give limited evidence."
        )
    panel(
        "Do night customers also shop more by day?",
        "Eight weeks before launch vs eight after · all assigned customers",
    )
    table(
        read("day_cohorts")
        .replace({"night_buyer": {0: "No night order", 1: "Night buyer"}})
        .round(4)
    )
    st.write(
        "Day orders per customer were almost equal after launch. The difference in changes was −0.053 (95% CI −0.114 to +0.008). Customers self-select into night use. The randomized fee comparison also found no clear change in daytime frequency."
    )


def answers():
    heading("Answer table", "DuckDB  ·  Source v1.1  ·  All 12 questions")
    note(
        "<b>316,981 delivered orders</b> remain across 16 weeks. The post-launch sample contains 173,726, including 29,343 at night."
    )
    with st.expander("Reproduce the analysis in a notebook"):
        st.write(
            "Follow the midnight boundary test, margin calculation, experiment denominators and pilot sensitivity. Saved outputs are included. To rerun, place the notebook in the project root with the prepared extracts and install requirements-build.txt in your Jupyter environment."
        )
        download(
            "Download executed notebook",
            Path("Night-Owl.ipynb").read_bytes(),
            "Night-Owl.ipynb",
            "application/x-ipynb+json",
        )
    with st.expander("Cleaning audit and SQL setup"):
        table(read("audit"))
        st.code(Path("sql/clean.sql").read_text(), language="sql")
    rows = read("answers")
    for row in rows.itertuples():
        with st.expander(f"{row.id:02d}   {row.question}"):
            st.write(row.answer)
            st.code(row.sql, language="sql")
    download(
        "Download answers with SQL", (OUT / "answers.csv").read_bytes(), "answers.csv", "text/csv"
    )


def chat():
    heading("Ask the data", "Local question matching  ·  No external AI service")
    st.caption(
        "Ask about one metric by city, week, band, group or store. Each new question starts from all launch deliveries. Start a follow-up with “What about…” to keep the last filters. Check the scope shown below the answer."
    )
    if "history" not in st.session_state:
        st.session_state.history = []
    prompt = None
    cols = st.columns(4)
    for col, sample in zip(
        cols,
        [
            "Night margin by city",
            "Weekly AOV in Mumbai",
            "Free delivery lift",
            "Night repeat by group",
        ],
    ):
        if col.button(sample, width="stretch"):
            prompt = sample
    typed = st.chat_input("Try “On-time rate for night orders in Bengaluru by week”", max_chars=250)
    if typed or prompt:
        q = typed or prompt
        answer, frame, context = ask(data(), q, st.session_state.get("context"))
        st.session_state.context = context
        st.session_state.history.append((q, answer, frame))
        st.session_state.history = st.session_state.history[-8:]
    if st.session_state.history and st.button("Clear chat"):
        st.session_state.history = []
        st.session_state.context = {}
        st.rerun()
    for q, answer, frame in st.session_state.history:
        st.chat_message("user").text(q)
        with st.chat_message("assistant"):
            st.markdown(answer)
            if frame is not None:
                table(frame)


logo, report = st.columns([5, 1], vertical_alignment="center")
with logo:
    st.html("""<div class="brand"><div class="mark"></div>
    <div><small>ZIPPTO &nbsp; / &nbsp; ANALYTICS</small><b>Night Owl</b></div></div>""")
pdf = OUT / "pdf" / "night-owl.pdf"
if IN_BROWSER:
    report.html('<a class="file-action" href="./output/pdf/night-owl.pdf" target="_blank" rel="noopener">Report PDF ↗</a>')
elif pdf.exists():
    report.download_button(
        "Report PDF",
        pdf.read_bytes(),
        "night-owl.pdf",
        "application/pdf",
        icon=":material/download:",
        width="stretch",
    )
pages = {
    "Explorer": explorer,
    "Break-even": breakeven,
    "Experiment": experiment,
    "Outlook": outlook,
    "Answers & SQL": answers,
    "Ask the data": chat,
}
page = st.pills(
    "View", list(pages), default="Explorer", required=True, label_visibility="collapsed"
)
pages[page]()
st.caption("Zippto Night Owl   /   v1.1   ·   Delivered orders   ·   INR   ·   IST")
