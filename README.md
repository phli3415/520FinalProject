# GitSkills: adoption and purpose of agent skills (CS520 / MSR 2027 Mining Challenge)

Team ai_slop_busters. Dataset: GitSkills (Zenodo 10.5281/zenodo.21875637;
Parquet mirror `huggingface.co/datasets/mvaccargiu/gitskills`).

- **Q1a** How quickly does the skill format spread across repositories?
- **Q1b** Which projects adopt first (language, popularity, age, activity)?
- **Q2** What do developers codify in skills, and in which contexts?

## Setup

Requires Python 3.12 or newer (`scipy==1.18.1` does not install on 3.11 or older).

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
| Figure 1: weekly adoptions with segmented fit | q1a_segmented.py | results/q1a_figure1.png |
| RQ1a growth rate + break point (segmented regression, BIC) | q1a_segmented.py | results/q1a_segmented.txt |
| Monthly adoption chart (not in the report) | q1a_curve.py | results/q1a_monthly.png |
| Table 3: early, middle and late adopters | q1b_early_adopters.py | results/q1b_descriptives.csv |
| Table 4: ordinal regression | q1b_early_adopters.py | results/q1b_ordinal.csv |
| RQ1b checks (cut points, boundaries) | q1b_early_adopters.py | results/q1b_binary.csv, results/q1b_robustness.csv |

Expected from `q1b_early_adopters.py`: 11,323 repos (early 1,743; middle 3,586; late 5,994).

## Q2 sample, labels, agreement and analysis (`DataProcessing/`)

### Sampling

These scripts read a local DuckDB build of the dataset (`DB/gitskills.duckdb`,
about 29 GB, git-ignored). Build it once from the project root:

```bash
.venv/bin/python DB/scripts/download.py      # Parquet files into DB/raw/ (13 GB, pinned revision)
.venv/bin/python DB/scripts/import_duckdb.py # DB/gitskills.duckdb
```

Then generate the sample:

```bash
.venv/bin/python DataProcessing/q2_build_sample.py   # 330-skill sample, skill texts, blank labeling sheet
```
This produces a 330-skill sample. The first 30 skills were reserved for calibration, which the team did not conduct; the remaining 300 skills were used for formal annotation.

### Agreement and final labels

The completed annotation sheets are stored in `DataProcessing/LabeledData/`. The formal analysis uses three raters: Jasper, Shahoj, and Swagat. Patrick's annotations were excluded before calculating formal inter-rater agreement.

Run:

```bash
.venv/bin/python DataProcessing/q2_agreement.py      # Fleiss' / Cohen's kappa from DataProcessing/LabeledData/
.venv/bin/python DataProcessing/q2_final_labels.py   # final labels by majority of three raters
.venv/bin/python DataProcessing/make_slide_figures.py # method figures
```

These scripts calculate inter-rater agreement and produce the final labels using the three formal raters. Final labels are assigned by majority vote when at least two raters agree; when all three assign different labels, one of the three labels is selected at random using a fixed seed (520), making the tie-breaking decisions reproducible across runs.

`q2_agreement.py` and `q2_final_labels.py` need only the files in
`DataProcessing/LabeledData/`, not the database. The annotation guideline is
`DataProcessing/Q2AnnotationGuideline.txt`; the sampling and labeling decisions
are in `Q2Plan.txt`. `DataProcessing/q1_build_adoption.py` builds the same Q1
table as `scripts/q1_build_base.py` from the local database, following `Q1Plan.txt`.
See `DataProcessing/README.md` for every output file.

Once `DataProcessing/output/q2_final_labels.csv` has been generated, run:

```bash
.venv/bin/python DataProcessing/analyze_q2.py
```

This script does not require the DuckDB database. It analyzes the 300 final labels and generates purpose and repository-context frequency tables, 95% Wilson confidence intervals, a cross-tabulation of the six most frequent purposes against repository context, a Pearson chi-square test, Cramer's V, and three figures.

| Report item | Script | Output |
|---|---|---|
| RQ2 sampling funnel (1,601,100 → 300) | `DataProcessing/q2_build_sample.py` | `DataProcessing/output/q2_summary.txt`, `DataProcessing/q2_sample.csv` |
| Inter-rater agreement (three formal raters) | `DataProcessing/q2_agreement.py` | `DataProcessing/output/q2_agreement.txt`, `DataProcessing/q2_labels_merged.csv` |
| Final purpose and context labels | `DataProcessing/q2_final_labels.py` | `DataProcessing/output/q2_final_labels.csv`, `DataProcessing/q2_final_summary.txt` |
| Purpose frequencies and 95% Wilson confidence intervals | `DataProcessing/analyze_q2.py` | `DataProcessing/output/tables/q2_purpose_frequency.csv` |
| Repository-context frequencies and 95% Wilson confidence intervals | `DataProcessing/analyze_q2.py` | `DataProcessing/output/tables/q2_context_frequency.csv` |
| Purpose-context cross-tabulation | `DataProcessing/analyze_q2.py` | `DataProcessing/output/tables/q2_purpose_context_counts_top6.csv`, `DataProcessing/output/tables/q2_purpose_context_row_percent_top6.csv` |
| Purpose-context association test | `DataProcessing/analyze_q2.py` | `DataProcessing/output/q2_analysis_summary.txt` |
| Purpose, context, and association figures | `DataProcessing/analyze_q2.py` | `DataProcessing/output/figures/fig_q2_*.png` |
| Pipeline, history coverage and Q1 funnel figures | `DataProcessing/make_slide_figures.py` | `DataProcessing/output/figures/*.png` |


## Layout

```
queries/   SQL (one file per derived table)
scripts/   Python: db connection, builders, analyses, plots
results/   small outputs (CSV, PNG) that slides/paper cite
data/      local caches, git-ignored
DB/scripts/       download the dataset and build the local DuckDB database
DataProcessing/   Q2 sampling, labeling sheets, agreement, final labels; method figures
Q1Plan.txt, Q2Plan.txt   analysis plans
```

All dates are bucketed in UTC (`SET TimeZone = 'UTC'`).
