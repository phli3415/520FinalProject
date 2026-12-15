# Data Processing

Scripts that turn the GitSkills database into the analysis inputs described in
`Q1Plan.txt` and `Q2Plan.txt`. Results are written to `output/`.

## Requirements

- `DB/gitskills.duckdb`, built by `DB/scripts/download.py` and `DB/scripts/import_duckdb.py`
- Python packages: `duckdb` (and `pytz` if you load timestamps into Python)

## Running

From the project root:

```
.venv\Scripts\python.exe DataProcessing\q1_build_adoption.py
.venv\Scripts\python.exe DataProcessing\q2_build_sample.py
```

Each script prints a summary, compares every count with the plan, and saves the
summary to `output/`. A `MISMATCH` line means the result differs from the plan.

Both scripts open the database read-only. They always produce the same output:
time is handled in UTC, and the Q2 sample is ordered with `md5()`.

## Q1 outputs

| File | Contents |
|---|---|
| `q1_repo_adoption.parquet` | 52,068 adopting repositories, one row each (main table) |
| `q1_repo_adoption_all_paths.parquet` | 113,834 repositories with any history, dated by their earliest file on any path |
| `q1_language_baseline.csv` | Language group shares across all 282,200 repositories |
| `q1_history_exclusion_check.csv` | Repositories with and without canonical history (Step 3.3) |
| `q1_summary.txt` | Sample funnel and checks |

Key columns in `q1_repo_adoption.parquet`:

| Column | Meaning |
|---|---|
| `adopted_at`, `adoption_month` | Earliest first commit under `.claude/skills/` (UTC) |
| `adopter_type` | `new_repo`, `existing_repo`, or `ambiguous` (Step 3.7) |
| `period` | `early`, `middle`, or `late` (Step 3.9) |
| `days_from_creation` | `adopted_at` minus repository creation, in days |
| `full_history` | Every canonical file has history (Section 6 check) |
| `is_large_repo` | More than 100 skill files |
| `in_q1a_main` | Q1a main sample (51,410 rows) |
| `in_q1b_sample` | Q1b sample, created before 2025-10-01 (11,323 rows) |
| `language_group`, `log_stars`, `log_forks`, `repo_age_days_at_release`, `has_license` | Model variables (Step 3.10) |

Filter on the `in_*` flags instead of rebuilding the samples. Timestamps are
stored as instants. Set `SET TimeZone = 'UTC'` in DuckDB before grouping by
date, or use `adoption_month`.

Not produced: commit activity (Step 5.3). It needs the optional GitHub GraphQL
script.

## Q2 outputs

| File | Contents |
|---|---|
| `DataProcessing/q2_sample.csv` | All 330 sampled skills: `Q2-001` to `Q2-030` unused (reserved for the skipped calibration), `Q2-031` to `Q2-330` for labeling |
| `DataProcessing/q2_skill_texts/Q2-xxx.md` | Full skill text as collected in July 2026 |
| `DataProcessing/q2_labels_rater_YourName.csv` | Blank template for the 300 labeling skills |
| `DataProcessing/q2_summary.txt` | Pool funnel and checks |
| `DataProcessing/q2_agreement.txt` | Inter-rater agreement statistics calculated using the three formal raters |
| `DataProcessing/q2_labels_merged.csv` | Every rater's labels side by side |
| `DataProcessing/q2_final_labels.csv` | Final labels by majority vote, with each vote and how it was decided |
| `DataProcessing/q2_final_summary.txt` | Counts of unanimous, majority, and random decisions |

Follow `DataProcessing/Q2AnnotationGuideline.txt` in this folder. Copy the template and
replace `YourName` with your own name. `Q2-001` to `Q2-030` are not labeled,
because the team skipped calibration. Label from the saved
text in `q2_skill_texts/`, not from the GitHub link. The
file on GitHub may have changed or been deleted since collection. Use the
repository link to read the README when judging `context`.

Fill in `purpose`, `context`, and optionally `notes`. Do not change
`sample_id`, because the sheets are joined on it to compute Fleiss' kappa.

### After labeling

The completed sheets are in `DataProcessing/LabeledData/`. `q2_labels.py` lists them and
names the raters whose labels decide the final labels.

Run the following commands from the project root:

```
.venv\Scripts\python.exe DataProcessing\q2_agreement.py
.venv\Scripts\python.exe DataProcessing\q2_final_labels.py
```
`DataProcessing/q2_agreement.py` calculates the inter-rater agreement using the three formal raters.
`DataProcessing/q2_final_labels.py` produces the final labels using majority vote when at least two raters agree; when all three raters disagree, one of the three labels is selected at random using a fixed seed (520), making the decision reproducible across runs.
These scripts require the annotation files in `LabeledData/`, but do not require the DuckDB database.

### Final descriptive and statistical analysis

After generating `q2_final_labels.csv`, run:

```
.venv\Scripts\python.exe DataProcessing\analyze_q2.py
```

This script reads `DataProcessing/output/q2_final_labels.csv` and analyzes the 300 final labels. It does not require the DuckDB database or the original skill dataset.
The script produces:

| File | Contents |
| --- | --- |
| `DataProcessing/output/tables/q2_purpose_frequency.csv` | Purpose-category counts, percentages, and 95% Wilson confidence intervals |
| `DataProcessing/output/tables/q2_context_frequency.csv` | Repository-context counts, percentages, and 95% Wilson confidence intervals |
| `DataProcessing/output/tables/q2_purpose_context_counts_top6.csv` | Counts crossing the six most frequent purpose categories with the three context categories |
| `DataProcessing/output/tables/q2_purpose_context_row_percent_top6.csv` | Row percentages for the same cross-tabulation |
| `DataProcessing/output/figures/fig_q2_purpose_distribution.png` | Purpose-category distribution |
| `DataProcessing/output/figures/fig_q2_context_distribution.png` | Repository-context distribution |
| `DataProcessing/output/figures/fig_q2_purpose_context_heatmap.png` | Purpose-context cross-tabulation heatmap |
| `DataProcessing/output/q2_analysis_summary.txt` | Summary of frequencies, confidence intervals, and purpose-context association statistics |

The purpose-context association analysis reports the Pearson chi-square statistic, degrees of freedom, p-value, Cramer's V, and expected-cell counts. The cross-tabulation includes only the six most frequent purpose categories.
Inter-rater agreement is calculated separately by `DataProcessing/q2_agreement.py` using the original independent ratings. The frequency tables and purpose-context association analysis use the final labels produced by q2_final_labels.py.
