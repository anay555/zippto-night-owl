"""Customer-level inference and demand scenarios. No order-level independence assumption."""

from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

OUT = Path("output")


def compare(frame, label, y, x=None):
    """Estimate free minus control. Linearize a ratio at each arm's own means."""
    y = np.asarray(y, dtype=float)
    x = np.ones(len(y)) if x is None else np.asarray(x, dtype=float)
    means, variances = [], []
    for arm in ["control", "free_delivery"]:
        take = frame.arm.eq(arm).to_numpy()
        value = y[take].sum() / x[take].sum()
        influence = (y[take] - value * x[take]) / x[take].mean()
        means.append(value)
        variances.append(influence.var(ddof=1) / take.sum())
    c, f = means
    se = np.sqrt(sum(variances))
    diff = f - c
    p = 2 * stats.norm.sf(abs(diff / se))
    return {
        "metric": label,
        "control": c,
        "free": f,
        "effect": diff,
        "low": diff - 1.96 * se,
        "high": diff + 1.96 * se,
        "p": p,
        "se": se,
    }


def experiment(db):
    u = db.sql("FROM participants ORDER BY customer_id").df()
    buyer = (u.n > 0).astype(int)
    measures = [
        ("Night orders / assigned user", u.n),
        ("Night conversion (pp)", 100 * buyer),
        ("Orders / night buyer", u.n, buyer),
        ("Night AOV (INR)", u.basket, u.n),
        ("Night CM / order (INR)", u.contribution, u.n),
        ("Night CM / assigned (INR)", u.contribution),
        ("Variable CM / assigned (INR)", u.incremental),
        ("All CM / assigned (INR)", u.total_cm),
        ("Day orders / assigned", u.day_n),
        ("Night GMV / assigned (INR)", u.basket),
        ("Day + night pre-store CM / assigned (INR)", u.all_variable),
    ]
    effects = [compare(u, *m) for m in measures]
    # Delta method on log(mean_free/mean_control), back-transformed to % lift.
    by_arm = u.groupby("arm").n.agg(["mean", "sem", "size", "sum"])
    log_ratio = np.log(by_arm.loc["free_delivery", "mean"] / by_arm.loc["control", "mean"])
    se = np.linalg.norm(by_arm["sem"] / by_arm["mean"])
    lift = 100 * np.expm1(log_ratio + np.array([0, -1.96, 1.96]) * se)
    effects.append(
        {
            "metric": "Relative frequency lift (%)",
            "control": np.nan,
            "free": np.nan,
            "effect": lift[0],
            "low": lift[1],
            "high": lift[2],
            "p": 2 * stats.norm.sf(abs(log_ratio / se)),
            "se": np.nan,
        }
    )
    pd.DataFrame(effects).to_csv(OUT / "effects.csv", index=False)
    by_arm["converted"] = u[buyer.eq(1)].groupby("arm").size()
    by_arm.to_csv(OUT / "arms.csv")

    sample_p = stats.chisquare(by_arm["size"]).pvalue
    city_p = stats.chi2_contingency(pd.crosstab(u.arm, u.city)).pvalue
    balance = []
    for name, v in [
        ("Pre orders", u.pre),
        ("Pre GMV (INR)", u.pre_gmv),
        ("Tenure (days)", u.tenure),
        ("Pre buyer (%)", 100 * (u.pre > 0)),
    ] + [(city + " (%)", 100 * (u.city == city)) for city in sorted(u.city.unique())]:
        result = compare(u, name, v)
        sd = np.sqrt(v.groupby(u.arm).var().mean())
        result["smd"] = result["effect"] / sd
        balance.append(result)
    pd.DataFrame(balance).to_csv(OUT / "balance.csv", index=False)
    # Check whether small chance imbalances explain the primary result.
    design = pd.concat(
        [
            u.arm.eq("free_delivery"),
            u[["tenure", "pre", "pre_gmv"]],
            u.pre.gt(0),
            pd.get_dummies(u.city, drop_first=True),
        ],
        axis=1,
    )
    X = np.column_stack([np.ones(len(u)), design.to_numpy(dtype=float)])
    fit = np.linalg.pinv(X)
    adjusted = []
    for metric, y in [("Night orders", u.n), ("Variable CM", u.incremental)]:
        coef = fit @ y.to_numpy()
        residual = y.to_numpy() - X @ coef
        # HC1 sandwich standard error for the treatment coefficient.
        se = np.linalg.norm(fit[1] * residual) * np.sqrt(len(u) / (len(u) - X.shape[1]))
        adjusted.append(
            {
                "metric": metric,
                "effect": coef[1],
                "low": coef[1] - 1.96 * se,
                "high": coef[1] + 1.96 * se,
                "p": 2 * stats.norm.sf(abs(coef[1] / se)),
            }
        )
    pd.DataFrame(adjusted).to_csv(OUT / "adjusted.csv", index=False)
    pd.DataFrame([{"split_p": sample_p, "city_p": city_p}]).to_csv(OUT / "checks.csv", index=False)

    w = db.sql("FROM weekly_users").df().pivot(index="customer_id", columns="wk", values="n")
    w = w.reindex(index=u.customer_id, columns=range(1, 9)).fillna(0)
    weeks = []
    for i in w.columns:
        result = compare(u, f"W{i}", w[i])
        result.update(orders=int(w[i].sum()), lift=100 * result["effect"] / result["control"])
        weeks.append(result)
    pd.DataFrame(weeks).to_csv(OUT / "weeks.csv", index=False)
    # Paired within customer, then compared between arms. Units are orders/user/week.
    early, late = w[[1, 2]].mean(axis=1), w[[7, 8]].mean(axis=1)
    # Outcomes are indicators for every assigned user, even those who never converted.
    habit = [
        compare(u, "2+ night orders", 100 * (u.n >= 2)),
        compare(u, "2+ distinct night weeks", 100 * (w.gt(0).sum(axis=1) >= 2)),
        compare(u, "Active in weeks 7 or 8", 100 * (late > 0)),
    ]
    # Holm adjustment across this exploratory family of three comparisons.
    results = pd.DataFrame(habit).sort_values("p")
    results["holm_p"] = (results.p * np.arange(len(results), 0, -1)).cummax().clip(upper=1)
    results.sort_index().to_csv(OUT / "habit.csv", index=False)
    db.sql("FROM price_inputs ORDER BY city,arm").df().to_csv(OUT / "pricing.csv", index=False)
    pd.DataFrame(
        [
            compare(u, "Weeks 1-2", early),
            compare(u, "Weeks 7-8", late),
            compare(u, "Late minus early", late - early),
        ]
    ).to_csv(OUT / "novelty.csv", index=False)

    # Choice of night use is post-treatment. These cohorts are descriptive only.
    cohorts = u.assign(night_buyer=buyer, change=u.day_n - u.pre).groupby("night_buyer")
    summary = cohorts.agg(
        users=("n", "size"),
        pre_day=("pre", "mean"),
        post_day=("day_n", "mean"),
        change=("change", "mean"),
    )
    gap = summary.loc[1, "change"] - summary.loc[0, "change"]
    gap_se = np.sqrt((cohorts.change.var() / cohorts.size()).sum())
    summary.to_csv(OUT / "day_cohorts.csv")
    pd.DataFrame(
        [{"change_gap": gap, "low": gap - 1.96 * gap_se, "high": gap + 1.96 * gap_se}]
    ).to_csv(OUT / "day_gap.csv", index=False)
    forecast(w.sum().to_numpy())


def forecast(y):
    """Compare simple one-step rules on the last four weeks. No lookahead."""
    runs = []
    for window in [1, 2, 4]:
        predictions = np.array([y[i - window : i].mean() for i in range(4, 8)])
        err = y[4:] - predictions
        runs.append({"window": window, "mae": abs(err).mean(), "rmse": np.sqrt(np.mean(err**2))})
    tests = pd.DataFrame(runs).sort_values("mae")
    tests.to_csv(OUT / "backtest.csv", index=False)
    window = int(tests.iloc[0].window)
    level = y[-window:].mean()
    # Rough planning range assuming a stable mean and independent weekly shocks.
    # Use the last four weeks to estimate recent variability even for a short rule.
    s = y[-4:].std(ddof=1)
    half_width = stats.t.ppf(0.975, 3) * s * np.sqrt(1 + 1 / window)
    rows = []
    for i, date in enumerate(pd.date_range("2026-11-23", periods=4, freq="7D"), 9):
        rows.append(
            {
                "week": i,
                "monday": date.date(),
                "forecast": level,
                "low": level - half_width,
                "high": level + half_width,
            }
        )
    pd.DataFrame(rows).to_csv(OUT / "forecast.csv", index=False)
