# GitSkills: adoption and purpose of agent skills (CS520 / MSR 2027 Mining Challenge)

Team ai_slop_busters. Dataset: GitSkills (Zenodo 10.5281/zenodo.21875637;
Parquet mirror `huggingface.co/datasets/mvaccargiu/gitskills`).

- **Q1a** How quickly does the skill format spread across repositories?
- **Q1b** Which projects adopt first (language, popularity, age, activity)?
- **Q2** What do developers codify in skills, and in which contexts?

## Setup

Requires Python 3.11 or newer (the macOS built-in Python 3.9 is too old).

```bash
python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt
```

By default the scripts query the public Hugging Face Parquet mirror directly
(no 44 GB download; DuckDB reads only the needed columns). To use a local copy:

```bash
export GITSKILLS_SRC=/path/to/gitskills.sqlite   # or a Parquet dir with the same layout
```

## Run

```bash
cd scripts
../.venv/bin/python q1_build_base.py   # builds data/repo_adoption.parquet (~10 s)
../.venv/bin/python q1a_curve.py       # results/q1a_monthly.csv + .png
../.venv/bin/python q1a_segmented.py   # results/q1a_weekly.csv, q1a_segmented.txt, q1a_figure1.png (RQ1a)
../.venv/bin/python q1b_early_adopters.py  # results/q1b_*.csv (RQ1b)
```

Expected from `q1_build_base.py`: 52,068 repos; 51,410 in the Q1a sample; 11,323 in the Q1b sample.

## Outputs used in the report

| Report item | Script | Output |
|---|---|---|
| Figure 1: monthly adoption | `q1a_curve.py` | `results/q1a_monthly.png` |
| RQ1a growth rate + break point (segmented regression) | `q1a_segmented.py` | `results/q1a_segmented.txt`, `results/q1a_figure1.png` |
| Table 2: early vs late adopters | `q1b_early_adopters.py` | `results/q1b_descriptives.csv` |
| Table 3: ordinal regression | `q1b_early_adopters.py` | `results/q1b_ordinal.csv` |
| RQ1b checks (cut points, boundaries) | `q1b_early_adopters.py` | `results/q1b_binary.csv`, `results/q1b_robustness.csv` |

Expected from `q1b_early_adopters.py`: 11,323 repos (early 1,743; middle 3,586; late 5,994).


## Layout

```
queries/   SQL (one file per derived table)
scripts/   Python: db connection, builders, analyses, plots
results/   small outputs (CSV, PNG) that slides/paper cite
data/      local caches, git-ignored
```

All dates are bucketed in UTC (`SET TimeZone = 'UTC'`).
