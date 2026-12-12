"""Q1a steps 4.1-4.3: weekly adoption, growth rate, segmented regression.

Input : data/repo_adoption.parquet  (from scripts/q1_build_base.py)
Output: results/q1a_weekly.csv, results/q1a_segmented.txt, results/q1a_figure1.png
Sample: main Q1a sample (is_large_repo = false), UTC, full Monday-start weeks
        inside 2025-10-01..2026-06-30 (partial edge weeks dropped).

Model : log(adoptions_w) = b0 + b1*t + b2*max(0, t - tau)   (continuous hinge)
        tau chosen by grid search over weeks (min 4 weeks each side) by SSE.
        b1 = growth before the break, b1 + b2 = growth after.
        Because tau is searched, the naive p-value for b2 is optimistic;
        we also report BIC vs. a single straight line.
"""
from math import erfc, exp, log, sqrt
from pathlib import Path

import duckdb
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
con = duckdb.connect()
con.sql("SET TimeZone = 'UTC'")
wk = con.sql(f"""
    SELECT date_trunc('week', adopted_at)::DATE AS week,
           count(*) FILTER (WHERE adopter_type = 'existing_repo') AS existing_repo,
           count(*) FILTER (WHERE adopter_type = 'new_repo')      AS new_repo,
           count(*) FILTER (WHERE adopter_type = 'ambiguous')     AS ambiguous,
           count(*)                                               AS total
    FROM '{ROOT / "data/repo_adoption.parquet"}'
    WHERE NOT is_large_repo
    GROUP BY 1 HAVING week >= DATE '2025-10-06' AND week <= DATE '2026-06-22'
    ORDER BY 1
""").df()
wk["cumulative"] = wk["total"].cumsum()
wk.to_csv(ROOT / "results/q1a_weekly.csv", index=False)


def fit(y):
    """Grid-search continuous hinge fit on log(y). Returns dict of results."""
    ly, n = np.log(y), len(y)
    t = np.arange(n, dtype=float)
    best = None
    for tau in range(4, n - 4):
        X = np.column_stack([np.ones(n), t, np.maximum(0, t - tau)])
        b, *_ = np.linalg.lstsq(X, ly, rcond=None)
        sse = float(((ly - X @ b) ** 2).sum())
        if best is None or sse < best[0]:
            best = (sse, tau, b, X)
    sse, tau, b, X = best
    s2 = sse / (n - 4)                      # 4 params incl. tau
    se = np.sqrt(np.diag(s2 * np.linalg.inv(X.T @ X)))
    # single straight line for comparison
    X1 = np.column_stack([np.ones(n), t])
    b1, *_ = np.linalg.lstsq(X1, ly, rcond=None)
    sse1 = float(((ly - X1 @ b1) ** 2).sum())
    bic = lambda s, k: n * log(s / n) + k * log(n)
    z = b[2] / se[2]
    return dict(tau=tau, b=b, se=se, z=z, p=erfc(abs(z) / sqrt(2)),
                bic_seg=bic(sse, 4), bic_line=bic(sse1, 2), n=n,
                fitted=np.exp(X @ b))


def describe(name, r):
    pre, post = r["b"][1], r["b"][1] + r["b"][2]
    lo, hi = r["b"][2] - 1.96 * r["se"][2], r["b"][2] + 1.96 * r["se"][2]
    return "\n".join([
        f"[{name}]  n = {r['n']} weeks",
        f"  break week        : {wk['week'][r['tau']]}",
        f"  growth before     : {exp(pre) - 1:+.1%} / week"
        f"  (doubling every {log(2) / pre:.1f} weeks)",
        f"  growth after      : {exp(post) - 1:+.1%} / week",
        f"  slope change b2   : {r['b'][2]:.3f}  95% CI [{lo:.3f}, {hi:.3f}]"
        f"  z = {r['z']:.1f}, naive p = {r['p']:.1g}",
        f"  BIC segmented/line: {r['bic_seg']:.1f} / {r['bic_line']:.1f}"
        f"  (lower is better; diff {r['bic_line'] - r['bic_seg']:.1f})",
    ])


fits = {c: fit(wk[c].to_numpy(float)) for c in ("total", "existing_repo", "new_repo")}

# Step 4.2 monthly view: MoM growth during the rapid period (Oct -> break month)
mo = con.sql(f"""
    SELECT strftime(date_trunc('month', adopted_at), '%Y-%m') AS month, count(*) AS n
    FROM '{ROOT / "data/repo_adoption.parquet"}' WHERE NOT is_large_repo
    GROUP BY 1 ORDER BY 1""").df()
brk_month = str(wk["week"][fits["total"]["tau"]])[:7]
rapid = mo[mo["month"] <= brk_month]["n"].to_numpy(float)
mom = (rapid[-1] / rapid[0]) ** (1 / (len(rapid) - 1)) - 1

report = "\n\n".join([
    "Q1a segmented regression on log weekly adoptions (main sample, UTC)",
    *(describe(k, v) for k, v in fits.items()),
    f"Monthly, {mo['month'].iloc[0]} -> {brk_month}: avg month-over-month growth "
    f"{mom:+.0%} (doubling every {log(2) / log(1 + mom):.1f} months); "
    f"{int(rapid[0]):,} -> {int(rapid[-1]):,} adoptions/month.",
    "Note: naive p ignores that the break week was searched; BIC gap is the "
    "safer evidence.",
])
(ROOT / "results/q1a_segmented.txt").write_text(report + "\n")
print(report)

# --- Figure 1: weekly adoptions by type, log scale, fitted hinge + break ---
INK, MUTED = "#2b2b2a", "#76756f"
fig, ax = plt.subplots(figsize=(10, 4.6), dpi=200)
x = wk["week"]
for col, name, color in [("total", "All adopting repos", INK),
                         ("existing_repo", "Existing repo added skills", "#2a78d6"),
                         ("new_repo", "New repo started with skills", "#eb6834")]:
    ax.plot(x, wk[col], "o", ms=3.5, color=color, alpha=0.55)
    ax.plot(x, fits[col]["fitted"], "-", lw=2, color=color, label=name)
brk = x[fits["total"]["tau"]]
ax.axvline(brk, color=MUTED, ls="--", lw=1)
r = fits["total"]
ax.set_yscale("log")
ax.text(brk, 25,
        f"  break: week of {brk:%b %d, %Y}\n"
        f"  {exp(r['b'][1]) - 1:+.0%}/wk before -> "
        f"{exp(r['b'][1] + r['b'][2]) - 1:+.0%}/wk after",
        fontsize=9, color=INK, va="bottom")
ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:,.0f}"))
ax.set_ylabel("Repos adopting that week (log)", color=MUTED, fontsize=10)
ax.set_xlabel("Adoption week (UTC)", color=MUTED, fontsize=10)
ax.grid(axis="y", color="#e6e5e0", linewidth=0.8, which="major"); ax.set_axisbelow(True)
for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
ax.spines["bottom"].set_color("#c3c2b7")
ax.tick_params(colors=MUTED, labelsize=9, length=0)
ax.legend(frameon=False, fontsize=9, loc="upper left", labelcolor=INK)
fig.tight_layout()
fig.savefig(ROOT / "results/q1a_figure1.png", facecolor="white")
print("saved results/q1a_figure1.png")
