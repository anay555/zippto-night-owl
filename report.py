"""Render the v1.1 decision report. Narrative figures are specific to the verified snapshot."""

from pathlib import Path

import pandas as pd
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

from scenarios import scenario

OUT = Path("output")
(OUT / "pdf").mkdir(exist_ok=True)
for face, win, linux in [
    ("R", "segoeui", "DejaVuSans"),
    ("B", "segoeuib", "DejaVuSans-Bold"),
    ("M", "consola", "DejaVuSansMono"),
]:
    path = Path("C:/Windows/Fonts") / (win + ".ttf")
    if not path.exists():
        path = Path("/usr/share/fonts/truetype/dejavu") / (linux + ".ttf")
    pdfmetrics.registerFont(TTFont(face, str(path)))

W, H = 600, 842
c = Canvas(str(OUT / "pdf" / "night-owl.pdf"), pagesize=(W, H), pageCompression=1)
c.setTitle("Zippto Night Owl | Contribution and the delivery fee experiment")
c.setAuthor("Night Owl analysis")
deep = "#13323B"
teal = "#087365"
light = "#E6F2EC"
ink = "#1C333B"
gray = "#4F646B"
rule = "#D4DFDE"
white = "#FFFFFF"
coral = "#B1442F"
pale = "#F3F6F5"
gold = "#EFB74B"
L = 40
R = 560
F = 520


def read(name):
    return pd.read_csv(OUT / (name + ".csv"))


def box(x, y, w, h, color, r=0):
    c.setFillColor(HexColor(color))
    c.roundRect(x, H - y - h, w, h, r, fill=1, stroke=0)


def line(x, y, x2, y2, col=rule, width=0.65):
    c.setLineWidth(width)
    c.setStrokeColor(HexColor(col))
    c.line(x, H - y, x2, H - y2)


def txt(x, y, t, size=10, font="R", color=ink, align="left", limit=None):
    t = str(t)
    if limit and pdfmetrics.stringWidth(t, font, size) > limit:
        size = min(size, limit / pdfmetrics.stringWidth(t, font, 1))
        if size < 7.2:
            print("Small type", round(size, 1), t)
    c.setFillColor(HexColor(color))
    c.setFont(font, size)
    a = {"left": c.drawString, "right": c.drawRightString, "center": c.drawCentredString}
    a[align](x, H - y, t)


def para(y, t, x=L, width=F, size=10.7, lead=15.5, color=ink, font="R"):
    current = ""
    for word in t.split():
        candidate = (current + " " + word).strip()
        if pdfmetrics.stringWidth(candidate, font, size) > width:
            txt(x, y, current, size, font, color)
            y += lead
            current = word
        else:
            current = candidate
    txt(x, y, current, size, font, color)
    return y + lead


def start(p, section, title, sub):
    c.bookmarkPage("p" + str(p))
    c.addOutlineEntry(section.title(), "p" + str(p))
    box(0, 0, W, 6, teal)
    box(40, 28, 20, 20, deep, 5)
    c.setFillColor(HexColor("#83E3C6"))
    c.circle(49, H - 38, 6, stroke=0, fill=1)
    c.setFillColor(HexColor(deep))
    c.circle(52, H - 35, 5.7, stroke=0, fill=1)
    txt(69, 42, "ZIPPTO   /   NIGHT OWL", 10, "B", deep)
    txt(R, 42, section.upper(), 9, "B", teal, "right")
    line(L, 59, R, 59)
    txt(L, 96, title, 23, "B", deep, limit=F)
    para(117, sub, size=10.2, lead=14, color=gray)
    line(L, 794, R, 794)
    txt(
        L,
        813,
        "Zippto Night Owl   /   v1.1      •      28 Sep - 22 Nov 2026      •      INR, IST",
        8.6,
        "R",
        gray,
    )
    txt(R, 813, f"{p:02d}    /    09", 9, "B", deep, "right")


def section(y, label):
    txt(L, y, label, 13.6, "B", deep, limit=F)


def callout(y, title, t, h=78):
    box(L, y, F, h, light, 8)
    txt(55, y + 21, title, 11.3, "B", teal)
    end = para(y + 39, t, 55, 488, 10.3, 14.3)
    if end - 10 > y + h:
        print("Check callout", title, end, y + h)


def table(y, header, rows, widths, align=None, h=23, size=9.6, highlight=(), neg=()):
    assert sum(widths) == F, (header, sum(widths))
    align = align or ["left"] + ["right"] * (len(widths) - 1)
    for j, row in enumerate([header] + list(rows)):
        fill = deep if j == 0 else light if j in highlight else (pale if j % 2 else white)
        box(L, y, F, h, fill)
        x = L
        for i, (cell, w, justify) in enumerate(zip(row, widths, align)):
            col = white if j == 0 else ink
            if j > 0 and i in neg:
                col = coral if str(cell).startswith("-") else teal
            face = "B" if j == 0 or j in highlight or (i in neg) else "R"
            pos = x + 7 if justify == "left" else x + w - 7
            txt(pos, y + h * 0.66, cell, size - 0.4 if not j else size, face, col, justify, w - 14)
            x += w
        y += h
    line(L, y, R, y)
    return y


def fmt_p(p):
    return "<0.001" if p < 0.001 else f"{p:.3f}"


def memo():
    start(
        1,
        "CFO memo",
        "End the blanket waiver. Pause expansion.",
        "Eight weeks of midnight delivery across four cities   /   Decision on pricing and store coverage",
    )
    box(40, 142, 520, 105, deep, 10)
    txt(57, 165, "NIGHT CONTRIBUTION PER ORDER", 9, "B", "#A3DCCB")
    txt(56, 211, "-₹21.52", 34, "B", "#FFBEA7")
    line(234, 159, 234, 229, "#46666C")
    txt(254, 170, "29,343 night orders lost ₹631,513 in total.", 12, "B", white)
    para(
        192,
        "Day orders earned ₹97.17 each. Keep a paid pilot in Bengaluru and Mumbai. Test fewer open stores in Hyderabad and Gurugram.",
        254,
        286,
        10.7,
        15.5,
        white,
    )
    section(280, "Three findings drive the decision")
    points = [
        (
            "01",
            "Store costs erase the gain on each basket.",
            "Each night order leaves ₹48.71 after the rider and packaging. The store costs ₹70.23 per order. At the current mix, an enabled store needs 47.2 orders a night to break even. It gets 32.7.",
        ),
        (
            "02",
            "Two cities account for 84% of night losses.",
            "Hyderabad loses ₹52.14 per order and Gurugram ₹50.65. Bengaluru is much closer to break-even at a ₹1.77 loss, followed by Mumbai at ₹9.41. All four cities lose money at the current mix.",
        ),
        (
            "03",
            "The extra orders fail to cover waived fees.",
            "Free delivery lifted orders per assigned user by 14.85% and repeat buying by 1.34 percentage points. It cost ₹12.48 in night contribution per assigned user before store costs. The final two weeks show no clear difference in active share.",
        ),
    ]
    for i, (n, title, body) in enumerate(points):
        y = 311 + i * 89
        txt(40, y, n, 13, "B", teal)
        txt(73, y, title, 11.8, "B", deep)
        para(y + 18, body, 73, 480, 10.55, 14.8)
    callout(
        567,
        "What to test next",
        "At ₹25 per delivery the current footprint still projects a ₹368,029 loss. Test two stores instead of four in each high-loss city. At 90% retained demand, both cities’ estimated margins are positive but their intervals cross zero. Require a local gain and stable service before scaling.",
        87,
    )
    section(686, "Risks to watch")
    para(
        707,
        "Fewer open stores may slow delivery or shift demand into nearby stores. Night on-time delivery is 80.31%, but night refunds consume 2.72% of GMV versus 1.81% by day. The fee experiment cannot tell us what happens if night service stops. Longer-term retention remains unknown.",
        size=10.5,
        lead=15,
    )
    txt(
        L,
        776,
        "Basis   /   Cost-sheet contribution before corporate overhead. See pp. 3-6 for assumptions and intervals.",
        8.9,
        "R",
        gray,
    )
    c.showPage()


def fee_test():
    start(
        4,
        "Experiment",
        "More orders, less contribution",
        "The randomized offer waived the ₹25 night fee. Outcomes cover all eight weeks after assignment.",
    )
    section(154, "Who entered the test?")
    table(
        167,
        ["Assignment", "Customers", "Night buyers", "Night orders", "Fee paid"],
        [
            ["Control", "20,902", "4,426", "13,589", "₹25"],
            ["Free delivery", "21,098", "4,542", "15,754", "₹0"],
        ],
        [127, 104, 103, 102, 84],
        h=21,
    )
    para(
        250,
        "All 42,000 customers have one assignment dated 28 September. All observed night fees match assignment. A 50/50 split test gives p = 0.339. The city-mix test gives p = 0.492. Prior orders average 3.414 vs 3.408. The free arm has 1.05 percentage points more prior buyers (p = 0.002) and 2.95 days less tenure (p = 0.009). The largest absolute standardized difference is 0.031.",
        size=10.1,
        lead=14.4,
    )
    section(330, "Free delivery minus control")
    labels = [
        "Night orders / assigned",
        "Converted (%)",
        "Orders / night buyer",
        "Night AOV (₹)",
        "Night CM / order (₹)",
        "Night CM / assigned (₹)",
        "Pre-store CM / assigned (₹)",
        "All CM / assigned (₹)",
        "Day orders / assigned",
    ]
    rows = []
    for i, r in enumerate(read("effects").head(9).itertuples()):
        k = 4 if i == 0 else 3 if i in [2, 8] else 2
        rows.append(
            [
                labels[i],
                f"{r.control:.{k}f}",
                f"{r.free:.{k}f}",
                f"{r.effect:+.{k}f}",
                f"[{r.low:+.{k}f}, {r.high:+.{k}f}]",
                fmt_p(r.p),
            ]
        )
    table(
        343,
        ["Measure", "Control", "Free", "Effect", "95% CI for effect", "p"],
        rows,
        [148, 65, 63, 65, 124, 55],
        h=21,
        size=9.3,
        highlight=(1, 7),
    )
    para(
        573,
        "Conversion means at least one night delivery. The difference is in percentage points. Buyer frequency and AOV describe the orders and buyers observed in each arm. The waiver may change who buys.",
        size=9.8,
        lead=13.8,
        color=gray,
    )
    callout(
        610,
        "Which margin matters for pricing?",
        "Allocated night CM falls ₹19.17 per user. The ₹12.48 pre-store decline better isolates pricing because the bill is shared. Including daytime orders, pre-store contribution still falls ₹7.47 per assigned customer (95% CI -₹13.77 to -₹1.16, exploratory p = 0.020).",
        84,
    )
    section(722, "Robustness check")
    para(
        741,
        "After adjusting for city, tenure, prior buyer status, orders and GMV, the effect remains +0.0969 night orders per user (95% CI +0.0672 to +0.1265) and -₹12.49 before store costs (HC1 robust errors). The full-price scenario assumes no spillovers or change in capacity.",
        size=9.9,
        lead=13.7,
    )
    c.showPage()


def trajectory():
    start(
        5,
        "Novelty and retention",
        "The frequency lift faded",
        "Free delivery raised night orders per assigned user by 14.85% overall (95% CI 10.09% to 19.83%).",
    )
    section(153, "Night orders per 100 assigned customers")
    w = read("weeks")
    for x, label, color in [(375, "Free delivery", teal), (488, "Control", "#B37B16")]:
        box(x, 144, 9, 9, color, 2)
        txt(x + 14, 152, label, 9, "B", gray)

    def xpos(i):
        return 73 + 66 * i

    def ypos(v):
        return 317 - (v - 7.5) * 39

    for val in range(8, 12):
        txt(57, ypos(val) + 3, val, 9, "R", gray, "right")
        line(66, ypos(val), 550, ypos(val))
    for j in range(8):
        txt(xpos(j), 332, "W" + str(j + 1), 9, "B", gray, "center")
    for field, col in [("free", teal), ("control", "#B37B16")]:
        last = None
        for j, v in enumerate(w[field] * 100):
            if last is not None:
                line(xpos(j - 1), last, xpos(j), ypos(v), col, 2.1)
            c.setFillColor(HexColor(col))
            c.circle(xpos(j), H - ypos(v), 3.2, stroke=0, fill=1)
            last = ypos(v)
    rows = []
    for r in read("novelty").itertuples():
        rows.append(
            [
                r.metric,
                f"{100 * r.effect:+.2f}",
                f"[{100 * r.low:+.2f}, {100 * r.high:+.2f}]",
                fmt_p(r.p),
            ]
        )
    table(
        354,
        ["Window", "Extra orders / 100 / week", "95% CI", "p"],
        rows,
        [146, 157, 131, 86],
        h=21,
        highlight=(3,),
    )
    para(
        461,
        "For each customer, subtract the early weekly mean from the late mean and compare these changes across arms. The decline fits a novelty effect. Time-specific promotions or spillovers could also explain some of it. The final two weeks do not establish a lasting gain.",
        size=10.25,
        lead=14.2,
    )
    section(525, "Night buyers return, with little daytime difference")
    para(
        545,
        "7,687 of 8,968 night buyers ordered at least twice at night (85.72%). Compare each assigned customer’s daytime orders in the eight weeks before and after launch, including zeros.",
        size=10.3,
        lead=14,
    )
    table(
        579,
        ["Post-launch cohort", "Customers", "Before", "After", "Change"],
        [
            ["Night buyers", "8,968", "3.454", "3.439", "-0.015"],
            ["No night order", "33,032", "3.399", "3.437", "+0.038"],
        ],
        [174, 102, 79, 78, 87],
        h=20,
    )
    para(
        658,
        "The gap in changes was -0.053 day orders per user (95% CI -0.114 to +0.008). Customers choose when to shop. The randomized fee comparison also shows no clear daytime effect (+0.033, p = 0.275).",
        size=10.2,
        lead=14,
    )
    callout(
        695,
        "How to read the uncertainty",
        "Two-sided tests use customer-level errors, linearized ratios for AOV and CM, and log-scale intervals for lift. Secondary tests are exploratory. Only the three repeat and activity tests on page 6 use a multiple-testing correction. Shared costs and spillovers can weaken independence.",
        87,
    )
    c.showPage()


def policy():
    start(
        6,
        "Decision tests",
        "Repeat buying rose. Can pricing close the gap?",
        "Separate the observed fee experiment from the proposed change to store coverage.",
    )
    section(153, "The waiver brought buyers back during the offer")
    tab = read("habit")
    rows = [
        [
            r.metric,
            f"{r.control:.2f}%",
            f"{r.free:.2f}%",
            f"{r.effect:+.2f}",
            f"[{r.low:+.2f}, {r.high:+.2f}]",
            fmt_p(r.holm_p),
        ]
        for r in tab.itertuples()
    ]
    table(
        168,
        ["Night outcome", "Control", "Free", "Effect (pp)", "95% CI (pp)", "Holm p"],
        rows,
        [147, 68, 62, 77, 103, 63],
        h=23,
        highlight=(1,),
    )
    para(
        281,
        "Include all 42,000 assignments so the comparison avoids conditioning on who bought. Ordering in two distinct weeks also rose. The final two weeks show no clear activity gap. There is no follow-up after the fee waiver ends, so enduring habit is unproven.",
        size=10.3,
        lead=14,
    )
    para(
        334,
        "pp = percentage points. The intervals are individual. Holm adjustment controls false positives across these three exploratory tests.",
        size=9.6,
        lead=13,
        color=gray,
    )
    section(383, "The ₹25 fee alone leaves a projected loss")
    inputs = read("pricing")
    raw = scenario(inputs, "observed")
    paid = scenario(inputs)
    pilot = scenario(inputs, "control", 2, 90)
    rows = [
        [
            city,
            *[f"{s.loc[city, 'cm']:,.0f}" for s in [raw, paid, pilot]],
            f"{pilot.loc[city, 'min_retained']:.1f}%",
        ]
        for city in paid.index
    ]
    rows.append(["Network", *[f"{s.cm.sum():,.0f}" for s in [raw, paid, pilot]], ""])
    table(
        398,
        ["City", "Observed (₹)", "All paid (₹)", "Pilot (₹)", "Break-even share"],
        rows,
        [98, 102, 98, 96, 126],
        h=22,
        highlight=(5,),
        neg=(3,),
    )
    para(
        550,
        "All paid multiplies each city’s control averages by its full assigned population. The pilot keeps four stores each in Bengaluru and Mumbai. It assumes two each in Gurugram and Hyderabad, retaining 90% of their projected paid orders. Deduct ₹2,300 per open store per night for 56 nights.",
        size=10.2,
        lead=14,
    )
    para(
        611,
        "Break-even share is the paid demand needed to cover each city’s bill. The network pilot projects +₹87,868 (95% CI ₹33,572 to ₹142,165). An extra ₹5 per trip in the pilot cities reduces this to +₹44,956 (−₹8,266 to +₹98,178). These intervals reflect customer sampling only, with retention and costs held fixed.",
        size=10.2,
        lead=14,
    )
    callout(
        678,
        "How to test the assumptions",
        "Store coverage was never randomized. At a constant ₹25 fee, randomly alternate two and four stores within city and weekday. Measure total city-night contribution, rejected orders, refunds and on-time delivery. Check for carryover and capacity constraints before scaling.",
        91,
    )
    c.showPage()


def outlook():
    start(
        7,
        "Forecast and AI review",
        "Plan for about 3,540 orders a week",
        "Forecast from 22 November 2026, assuming the same delivery fee mix and 16 enabled night stores.",
    )
    section(156, "Four-week night demand plan")
    rows = [
        [
            f"W{r.week}",
            pd.Timestamp(r.monday).strftime("%d %b %Y"),
            f"{r.forecast:,.0f}",
            f"{r.low:,.0f} to {r.high:,.0f}",
        ]
        for r in read("forecast").itertuples()
    ]
    table(
        170,
        ["Launch week", "Week beginning", "Night orders", "Weekly range"],
        rows,
        [110, 145, 108, 157],
        ["left", "left", "right", "right"],
        h=23,
    )
    para(
        307,
        "The last observed week is the point forecast for each horizon, giving 14,152 orders in total. The rough weekly range uses the last four weeks’ sample deviation and a t multiplier with three degrees of freedom. It assumes independent, stable shocks and excludes model selection uncertainty.",
        size=10.4,
        lead=14.6,
    )
    section(374, "Why use the last week?")
    table(
        387,
        ["Rule", "Mean absolute error", "Root mean squared error"],
        [
            ["Last week", "55.0", "63.3"],
            ["Prior 2 weeks’ mean", "77.5", "88.3"],
            ["Prior 4 weeks’ mean", "89.1", "120.6"],
        ],
        [172, 155, 193],
        h=21,
        highlight=(1,),
    )
    para(
        491,
        "Each rule predicted weeks 5 to 8 one week ahead, using only earlier weeks. The lowest error wins. Four test weeks cannot establish seasonal patterns or validate longer horizons. Reforecast after pricing, opening hours or store coverage changes.",
        size=10.2,
        lead=14,
    )
    line(40, 540, 560, 540)
    section(567, "AI use and verification")
    for y, label, t in [
        (
            594,
            "Where AI helped",
            "Codex drafted the cleaning SQL, customer-level tests, forecast, dashboard and memo. The local question tool uses explicit keyword rules and filtered data. It can miss unfamiliar phrasing.",
        ),
        (
            655,
            "A mistake it made",
            "An initial AI query looked for the same order ID under multiple statuses. It found no matches. Inspecting refund examples revealed the -R suffix. Removing it after deduplication matched all 10,005 refunds and kept credits out of the order count.",
        ),
        (
            730,
            "How it was checked",
            "A separate pandas pass recalculated the 12 metrics from the raw files, using an explicit 330-minute offset and city-level fixed bills. The checks matched the SQL. Both implementations used the same cost-sheet interpretation.",
        ),
    ]:
        txt(40, y, label, 10.6, "B", teal)
        para(y, t, 175, 385, 10, 13.8)
    c.showPage()


def quality():
    start(
        2,
        "Data quality",
        "From 340,249 rows to 316,981 deliveries",
        "The audit starts with all 16 weeks, 3 August to 22 November 2026. Each row count follows the prior step.",
    )
    section(160, "Cleaning ledger")
    rows = []
    labels = [
        "Convert UTC timestamps",
        "Resolve city labels",
        "Remove repeated IDs",
        "Exclude test events",
        "Separate refund credits",
        "Exclude cancellations",
        "Keep post-launch orders",
    ]
    for label, r in zip(labels, read("audit").itertuples()):
        rows.append([label, *[f"{v:,}" for v in [r.before, r.affected, r.after]]])
    table(
        174,
        ["Step", "Before", "Affected", "After"],
        rows,
        [226, 98, 98, 98],
        h=24,
        highlight=(6, 7),
    )
    para(
        386,
        "The first two steps change fields. The final step selects a time window for launch metrics. Q1 still uses every cleaned week.",
        size=9.6,
        lead=13,
        color=gray,
    )
    for y, title, body in [
        (
            438,
            "Local time determines the order window",
            "All 102,224 legacy POS rows end in Z. Convert those to IST (+05:30) and keep the 238,025 app timestamps local. Conversion changes 10,423 calendar dates and 17,710 day/night labels. Night runs from 00:00 inclusive to 04:00 exclusive. Launch starts at midnight on 28 September.",
        ),
        (
            525,
            "One event per ID, after normalization",
            "Store IDs map 13 city spellings to four markets, including BLR, Bombay, Gurgaon and Hyd. Only 1,133 rows are exact repeats. All repeated IDs agree after city and time normalization. The 3,702 extras include 3,477 deliveries, 102 cancellations and 123 refunds. Deduplication reduces 917 test rows to 900 unique tests.",
        ),
        (
            628,
            "Refunds follow the purchase",
            "Strip the final -R, sum each negative credit as a positive refund and attach it to the original order. All 10,005 refunds match. Of these, 4,303 cross the day/night boundary and 33 cross launch. Net GMV subtracts them once. Refunded deliveries still count as deliveries.",
        ),
    ]:
        section(y, title)
        para(y + 19, body, size=10.3, lead=14.3)
    callout(
        707,
        "Reconciliation checks",
        "Zero missing delivery times, unmatched customer, store or rider records, or night orders at disabled stores. A separate pandas calculation reproduced all 12 SQL results.",
        67,
    )
    c.showPage()


def unit():
    start(
        3,
        "Unit economics",
        "Store volume determines the loss",
        "All values below are rupees per delivered order unless marked. The two bands use order placement time.",
    )
    section(156, "How a basket becomes contribution")
    econ = read("economics")
    a = econ[econ.market == "All"].set_index("band")
    components = [
        ("Gross merchandise value", "aov"),
        ("Less customer discount", "discount"),
        ("Goods margin at 22%", None),
        ("Plus delivery fee", "fee"),
        ("Net revenue", "revenue"),
        ("Less rider cost", "rider"),
        ("Less packaging", "pack"),
        ("Before store costs", "before_store"),
        ("Less night store cost", "store_cost"),
        ("Contribution per order", "cm"),
    ]
    rows = []
    for title, key in components:
        values = a[key] if key else (a.aov - a.discount) * 0.22
        rows.append([title, *[f"{values[b]:,.2f}" for b in ["Night", "Day"]]])
    table(169, ["Per order", "Night", "Day"], rows, [258, 131, 131], h=19.4, highlight=(5, 8, 10))
    para(
        401,
        "Net revenue = 22% × (GMV − discount) + delivery fee. Riders cost ₹58 at 00–03h, ₹42 at 04–05h and 22–23h, and ₹34 at 06–21h. Packaging costs ₹7. Rounding applies after aggregation.",
        size=9.8,
        lead=13.5,
        color=gray,
    )
    section(451, "Each city loses money at night")
    rows = []
    for band in ["Night", "Day"]:
        for r in (
            econ[(econ.band == band) & (econ.market != "All")]
            .sort_values("cm", ascending=False)
            .itertuples()
        ):
            rows.append(
                [
                    r.market,
                    band,
                    f"{r.orders:,}",
                    *[f"{v:.2f}" for v in [r.aov, r.revenue, r.rider + r.pack, r.store_cost, r.cm]],
                ]
            )
    table(
        464,
        ["City", "Band", "Orders", "GMV", "Revenue", "Rider + pack", "Store", "CM"],
        rows,
        [82, 49, 61, 61, 69, 80, 56, 62],
        ["left", "left"] + ["right"] * 6,
        h=19.2,
        size=9.3,
        neg=(7,),
    )
    para(
        657,
        "16 enabled stores × 56 nights × ₹2,300 = ₹2,060,800. Allocate each bill across its own orders. Keep empty store-nights as cost-only rows. All 896 had orders in this sample. At the same sales mix, breaking even requires 44.2% more night volume.",
        size=10.1,
        lead=14,
    )
    callout(
        708,
        "Refund sensitivity",
        "The cost sheet uses gross GMV less discounts. If refunds also reduce the goods margin at 22%, contribution moves to -₹24.36 at night and +₹94.88 by day. The decision holds.",
        66,
    )
    c.showPage()


def answer_pages():
    answers = read("answers")
    for p, subset in [(8, answers.head(6)), (9, answers.tail(6))]:
        start(
            p,
            "Answer table " + ("I" if p == 8 else "II"),
            "Answers and SQL  /  " + ("01 to 06" if p == 8 else "07 to 12"),
            "Run sql/clean.sql first in DuckDB. Q1 covers all weeks. Q10 and Q11 use raw rows. All others use launch orders.",
        )
        y = 145
        for row in subset.itertuples():
            query = row.sql.splitlines()
            answers_text = (
                row.answer.replace(" · ", "  ·  ").split(" / ") if row.id == 2 else [row.answer]
            )
            height = 43 + len(query) * 10.6 + (len(answers_text) - 1) * 13
            if p == 8:
                height += 23
            else:
                height += 13
            line(40, y, 560, y)
            txt(40, y + 18, f"{row.id:02d}", 10, "B", teal)
            txt(66, y + 18, row.question, 10.5, "B", deep, limit=485)
            for i, item in enumerate(answers_text):
                txt(66, y + 33 + 13 * i, item, 10.3, "B", teal)
            code_y = y + 40 + 13 * (len(answers_text) - 1)
            box(66, code_y, 494, len(query) * 10.6 + 7, pale, 3)
            for i, code in enumerate(query):
                txt(73, code_y + 10 + i * 10.6, code, 8.7, "M", ink, limit=480)
            y += height + 10
        print("Answer table end", p, y)
        c.showPage()


if __name__ == "__main__":
    for page in [memo, quality, unit, fee_test, trajectory, policy, outlook, answer_pages]:
        page()
    c.save()
