"""Q1b: which projects adopt agent skills first?

Input : data/repo_adoption.parquet  
Run   : cd scripts && ../.venv/bin/python q1b_early_adopters.py
Sample: fair sample = repos created before 2025-10-01, is_large_repo = false
        11,323 repos, so every repo could have adopted from the first month.
Output: results/q1b_descriptives.csv   Table 2: early / middle / late adopters
        results/q1b_ordinal.csv        Table 3: ordinal logit, odds ratios
        results/q1b_binary.csv         proportional-odds check + early-vs-late
        results/q1b_robustness.csv     ordinal model with other period boundaries
Reading: an odds ratio below 1 means the variable goes with EARLIER adoption.
Stars and forks are July 2026 snapshots: associations only.
"""
import sys
from pathlib import Path
import duckdb
import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy.stats import chi2_contingency
from statsmodels.miscmodels.ordinal_model import OrderedModel

ROOT = Path(__file__).resolve().parents[1]
# Optional argument: another path to repo_adoption.parquet.
PARQUET = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data/repo_adoption.parquet"
RESULTS = ROOT / "results"
LANGS = ["TypeScript", "Python", "JavaScript", "Shell", "HTML",
         "Rust", "Go", "C#", "Java"]               # plan: 10 groups + other + unlabeled
CUTOFF = pd.Timestamp("2025-10-01", tz="UTC")
PERIODS = ["early", "middle", "late"]


def load():
    con = duckdb.connect()
    con.sql("SET TimeZone = 'UTC'")
    df = con.sql(f"""
        SELECT repo_full_name, adopted_at, repo_created_at, language,
               stars, forks, license, full_history
        FROM '{PARQUET}'
        WHERE NOT is_large_repo AND repo_created_at < '2025-10-01'
    """).df()
    for c in ("adopted_at", "repo_created_at"):
        df[c] = pd.to_datetime(df[c], utc=True)
    df["log_stars"] = np.log1p(df["stars"].fillna(0))
    df["log_forks"] = np.log1p(df["forks"].fillna(0))
    df["age_days"] = (CUTOFF - df["repo_created_at"]).dt.days   # fixed before adoption
    df["age_years"] = df["age_days"] / 365.25
    lic = df["license"].fillna("").astype(str).str.strip().str.lower()
    df["has_license"] = (~lic.isin(["", "none", "null", "nan"])).astype(int)
    lang = df["language"].fillna("")
    df["lang_group"] = np.where(lang == "", "unlabeled",
                                np.where(lang.isin(LANGS), lang, "other"))
    return df


def assign_period(df, early_end="2026-02-01", middle_end="2026-04-01"):
    """Default boundaries match queries/q1_repo_adoption.sql."""
    a = df["adopted_at"]
    p = np.where(a < pd.Timestamp(early_end, tz="UTC"), "early",
                 np.where(a < pd.Timestamp(middle_end, tz="UTC"), "middle", "late"))
    return pd.Categorical(p, categories=PERIODS, ordered=True)


def cliffs_delta(x, y):
    """P(x > y) - P(x < y), from ranks (fast for large samples)."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    ranks = pd.Series(np.concatenate([x, y])).rank().to_numpy()
    u = ranks[:len(x)].sum() - len(x) * (len(x) + 1) / 2
    return 2 * u / (len(x) * len(y)) - 1


def describe(df):
    rows = []
    for p in PERIODS:
        g = df[df["period"] == p]
        rows.append({
            "period": p, "n": len(g),
            "median_stars": g["stars"].median(),
            "share_10plus_stars": (g["stars"] >= 10).mean(),
            "median_forks": g["forks"].median(),
            "median_age_years": g["age_years"].median(),
            "share_licensed": g["has_license"].mean(),
            **{f"lang_{l}": (g["lang_group"] == l).mean()
               for l in LANGS + ["other", "unlabeled"]},
        })
    e, l = df[df["period"] == "early"], df[df["period"] == "late"]
    deltas = {v: cliffs_delta(e[v], l[v]) for v in ("stars", "forks", "age_days")}
    ct = pd.crosstab(df["lang_group"], df["period"])
    chi2, pval, dof, _ = chi2_contingency(ct)
    v = np.sqrt(chi2 / (ct.to_numpy().sum() * (min(ct.shape) - 1)))
    return pd.DataFrame(rows), deltas, (chi2, pval, dof, v)


def design(df):
    X = pd.get_dummies(df["lang_group"], prefix="lang").astype(float)
    X = X.drop(columns="lang_other")     # reference group: other languages            
    for c in ("log_stars", "log_forks", "age_years", "has_license"):
        X[c] = df[c].astype(float)
    return X


def ordinal(df):
    X = design(df)
    res = OrderedModel(df["period"], X, distr="logit").fit(
        method="bfgs", disp=False, maxiter=2000)
    names = X.columns
    ci = res.conf_int().loc[names]
    return pd.DataFrame({"OR": np.exp(res.params[names]),
                         "CI_low": np.exp(ci[0]), "CI_high": np.exp(ci[1]),
                         "p": res.pvalues[names]})


def binary(df, later, earlier, label):
    d = df[df["period"].isin(later + earlier)]
    y = d["period"].isin(later).astype(int)        # 1 = the later group
    res = sm.Logit(y, sm.add_constant(design(d))).fit(disp=False, maxiter=500)
    ci = res.conf_int()
    return pd.DataFrame({"model": label, "OR": np.exp(res.params),
                         "CI_low": np.exp(ci[0]), "CI_high": np.exp(ci[1]),
                         "p": res.pvalues}).drop(index="const")


def main():
    RESULTS.mkdir(exist_ok=True)
    df = load()
    df["period"] = assign_period(df)
    print(f"Q1b fair sample: {len(df):,} repos (expected 11,323)")
    print(df["period"].value_counts().reindex(PERIODS).to_string(), "\n")

    t2, deltas, (chi2, pval, dof, v) = describe(df)
    t2.to_csv(RESULTS / "q1b_descriptives.csv", index=False)
    print("Table 2 (descriptives):\n", t2.round(3).T.to_string(), "\n")
    print("Cliff's delta, early vs late (positive = early higher):")
    for k, d in deltas.items():
        print(f"  {k}: {d:+.3f}")
    print(f"Language x period: chi2={chi2:.1f}, df={dof}, p={pval:.3g}, "
          f"Cramer's V={v:.3f}\n")

    t3 = ordinal(df)
    t3.to_csv(RESULTS / "q1b_ordinal.csv")
    print("Table 3 (ordinal logit; OR < 1 = earlier adoption):")
    print(t3.round(3).to_string(), "\n")

    # Proportional-odds check: each cut point as its own binary model.
    b1 = binary(df, ["middle", "late"], ["early"], "middle+late vs early")
    b2 = binary(df, ["late"], ["early", "middle"], "late vs early+middle")
    b3 = binary(df, ["late"], ["early"], "late vs early (fallback)")
    pd.concat([b1, b2, b3]).to_csv(RESULTS / "q1b_binary.csv")
    print("Proportional-odds check (ORs should be similar across columns):")
    print(pd.DataFrame({"ordinal": t3["OR"], "cut1": b1["OR"],
                        "cut2": b2["OR"]}).round(3).to_string(), "\n")

    # Robustness: move the early/middle boundary 
    rob = []
    for early_end in ("2026-01-01", "2026-02-01", "2026-03-01"):
        d = df.copy()
        d["period"] = assign_period(d, early_end=early_end)
        t = ordinal(d)
        t["early_period_ends"] = early_end
        rob.append(t)
    rob = pd.concat(rob)
    rob.to_csv(RESULTS / "q1b_robustness.csv")
    print("Robustness (same side of 1 across boundaries = robust):")
    print(rob.pivot_table(index=rob.index, columns="early_period_ends",
                          values="OR").round(3).to_string())


if __name__ == "__main__":
    main()
