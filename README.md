# Zippto Night Owl

**Night deliveries lost ₹21.52 each across 29,343 orders.** Daytime deliveries earned ₹97.17 each. End the blanket delivery-fee waiver and test a smaller network before opening more stores.

[**Open the live Streamlit dashboard**](https://anay555.github.io/zippto-night-owl/) · [Report and CFO memo](https://anay555.github.io/zippto-night-owl/output/pdf/night-owl.pdf) · [Executed notebook](Night-Owl.ipynb) · [12 answers with SQL](output/answers.md) · [Walkthrough](WALKTHROUGH.md)

**Growth has a point.** Free delivery increased repeat buying by 1.34 percentage points across all assignments. The last two weeks show an uncertain activity gap. Even counting daytime orders, the waiver reduced pre-store contribution by ₹7.47 per assigned customer over eight weeks.

![Night Owl dashboard, all four cities with the night filter](output/explorer.png)

## Use the dashboard

The [public dashboard](https://anay555.github.io/zippto-night-owl/) runs the same [Streamlit app](app.py) in your browser through [stlite](https://github.com/whitphx/stlite). GitHub Pages serves the app and prepared data. No sign-in is required.

While Python loads, the opening table already supports all four filters and city-to-store drill-down. [build.py](build.py) calls the same summary function as Explorer for each selection, including repeat buyers across weeks. If you interact with that table, select **Open full Streamlit dashboard** when ready. The full app starts with the default night view.

To check a result, leave **Night** selected and choose **Bengaluru**. The 10,070 deliveries earned ₹49.39 each before store costs. The ₹51.16 store allocation brings contribution to −₹1.77 per order. Open **How the numbers add up** below the drill-down for the calculation.

### Run locally

For a local copy, use Python 3.12 and run from the project root.

```shell
python -m venv .venv
```

Activate that environment with `.venv\Scripts\Activate.ps1` on Windows or `source .venv/bin/activate` on macOS or Linux. Then run

```shell
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8516
```

Open `http://127.0.0.1:8516` after startup. On Windows you can also use **Start Night Owl.cmd** after installing the packages. The app uses the included [Parquet extract](output/dashboard.parquet) and compact result tables. No API key, external model or raw data is required for viewing. This snapshot covers the eight launch weeks. Launch week 1 begins 28 September 2026. All money is INR and clocks are IST.

- **Explorer** starts at night across four markets. Select either band or combine both, then filter by city, launch week and experiment group. Select a market and store in the lower table for hourly detail. Download the filtered table or expand the cost breakdown.
- **Break-even** compares three fee policies and tests fewer night stores in Gurugram and Hyderabad. Change demand retention or extra rider cost to see when the decision changes.
- **Experiment** uses all 42,000 assignments, including non-buyers. Compare repeat purchases, shopping across multiple weeks and late activity. Open its randomization panel for baseline checks and weekly estimates.
- **Outlook** compares daytime behavior and reports four weeks of demand projections. The later weeks fall outside the input data.
- **Answers & SQL** includes the cleaning audit, setup and 12 executable queries.
- **Ask the data** recognizes a limited set of metrics and groupings locally. Try “Night margin by city”, “What about day?”, “Week 3 control AOV in Mumbai” or “What share of orders are night orders?” Check the displayed scope. Unsupported wording can be misinterpreted. The experiment and forecast responses are whole-study results.

## Reproduce the analysis

The [executed notebook](Night-Owl.ipynb) shows how clock conversion, store costs and customer denominators affect the result. Open it in Jupyter or VS Code with a Python kernel using the packages in `requirements-build.txt`. Run from the project root. The notebook uses the prepared extracts, with an optional final SQL check when the raw files are available.

Use the [original v1.1 archive](https://d2ufls9ug2ki79.cloudfront.net/uploaded/1797833337810-zippto_night_owl_v1.1.zip) supplied with the challenge. Extract the files directly into `raw/`, so that `raw/orders.csv` and `raw/cost_sheet.json` exist. Source CSVs, local environments and intermediate checks are excluded from Git.

```shell
python -m pip install -r requirements-build.txt
python build.py
python verify.py
python -m unittest test_calendar test_dashboard
python report.py
```

The report renderer uses Segoe UI and Consolas on Windows, or DejaVu Sans and Mono on Linux. The included PDF was reviewed on Windows. Report prose, tests and interpretation are specific to v1.1. Recheck the text and pagination before using another dataset. Restart Streamlit after a rebuild to refresh its cached extract.

| File | Purpose |
|---|---|
| [sql/clean.sql](sql/clean.sql) | Normalize time and city, remove duplicate events, reconcile credits, price every delivered order and enabled store-night |
| [sql/answers.sql](sql/answers.sql) | Run after the cleaning script in the same DuckDB connection |
| [sql/experiment.sql](sql/experiment.sql) | Build one record per randomized customer and the weekly counts |
| [build.py](build.py) | Run data integrity checks, answer queries and export dashboard data |
| [analysis.py](analysis.py) | Estimate treatment effects, robust sensitivity, novelty, day cohorts and the forecast |
| [scenarios.py](scenarios.py) | Project eight-week contribution under changes to price, store coverage, retained demand and rider cost |
| [verify.py](verify.py) | Independently recalculate the answers and selected treatment effects with pandas |
| [app.py](app.py) and [metrics.py](metrics.py) | Render the app and calculate filtered ratios from individual deliveries |
| [report.py](report.py) | Create the report and embed the executed queries |

## Decisions behind the metrics

1. **Order identity.** Event IDs are unique after city and timestamp normalization. Store IDs give a consistent city. Convert the UTC source before selecting hours or weeks. Remove the trailing `-R` only on refund events and attach the credit to the purchase. The [audit](output/audit.csv), [alias map](output/city_map.csv) and [diagnostics](output/checks.json) show the impact.
2. **Economics.** The cost sheet defines net revenue as 22% × (gross GMV − discount) + fee. Subtract hourly rider cost, ₹7 packaging and the store-night allocation. Refunds reduce net GMV. The [sensitivity column](output/economics.csv) also lets them reduce goods margin. The [hourly detail](output/hourly.csv) contains component totals and the [store calendar](output/calendar.csv) reconciles ₹2,060,800 of fixed costs. There are no empty nights in v1.1. A separate test inserts one in memory.
3. **Customers.** Repeat uses customers with at least two orders within the current selection divided by distinct buyers in that selection. Delivery on the promised minute counts as on time. The extract replaces customer IDs with stable numeric keys for distinct counts and excludes order IDs, rider IDs and exact timestamps. These data are pseudonymized.
4. **Experiment.** The primary outcome is delivered night orders per assigned customer. [Effects](output/effects.csv) use free minus control, with two-sided 95% intervals. [Baseline balance](output/balance.csv), [covariate adjustment](output/adjusted.csv) and [novelty](output/novelty.csv) test the interpretation. Shared bills complicate the allocated margin comparison. Pre-store contribution per assignment is more useful for the fee decision when the footprint is fixed.
5. **Demand.** [Rolling errors](output/backtest.csv) select the last observed week. The [forecast](output/forecast.csv) assumes stable pricing and availability. The [daytime comparison](output/day_cohorts.csv) is observational.
6. **Habit.** [Three exploratory outcomes](output/habit.csv) use every assignment as the denominator. Holm correction adjusts their p-values for testing three related hypotheses. Intervals are pointwise. Late activity is a proxy observed while the offer ran. Lasting habit requires a post-offer measurement.
7. **Policy.** Multiply each city's [arm-specific means](output/pricing.csv) by its full assigned population. This holds city weights fixed. Charging everyone ₹25 projects a ₹368,029 loss at 16 stores. With two stores each in Gurugram and Hyderabad and 90% local demand retained, the network projects +₹87,868. Only the price was randomized. Demand retention and incremental travel costs are assumptions. Pilot both cities before relying on that projection.
8. **Uncertainty.** At unchanged rider cost, the pilot's modeled mean contribution has a 95% interval from ₹33,572 to ₹142,165. At ₹5 extra per retained order in the pilot cities, it spans −₹8,266 to ₹98,178. These pointwise intervals estimate sampling uncertainty under fixed operating assumptions. Shared local shocks or changes in retention could move results outside these ranges.

For a customer with pre-store margin M and night count N, an extra rider charge r changes margin to M − rN. The variance is Var(M) + r² Var(N) − 2r Cov(M,N). Divide by the sample count in each city and arm to estimate the variance of its mean. Multiply by squared projected population and squared retention, then add variances across independent groups. Store bills are fixed. The independent pandas check reconstructs each customer's margin at three rider costs and checks the interval endpoints.

## AI and verification

Codex assisted with the SQL, Python, dashboard, checks and writing. An early exact-ID query found no shared statuses because the refund keys have a suffix. Sample inspection and the parent match check resolved that mistake. The first cohort calculation also referenced a column on the wrong table. The final version calculates changes directly from the grouped summary. The separate pandas pass matched all 12 answers. The report describes the remaining assumptions.
