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
| `q2_sample.csv` | All 330 sampled skills: `Q2-001` to `Q2-030` unused (reserved for the skipped calibration), `Q2-031` to `Q2-330` for labeling |
| `q2_skill_texts/Q2-xxx.md` | Full skill text as collected in July 2026 |
| `q2_labels_rater_YourName.csv` | Blank template for the 300 labeling skills |
| `q2_summary.txt` | Pool funnel and checks |

Follow `Q2AnnotationGuideline.txt` in this folder. Copy the template and
replace `YourName` with your own name. `Q2-001` to `Q2-030` are not labeled,
because the team skipped calibration. Label from the saved
text in `q2_skill_texts/`, not from the GitHub link. The
file on GitHub may have changed or been deleted since collection. Use the
repository link to read the README when judging `context`.

Fill in `purpose`, `context`, and optionally `notes`. Do not change
`sample_id`, because the sheets are joined on it to compute Fleiss' kappa.

### After labeling

The completed sheets are in `LabeledData/`. `q2_labels.py` lists them and
names the raters whose labels decide the final labels.

```
.venv\Scripts\python.exe DataProcessing\q2_agreement.py
.venv\Scripts\python.exe DataProcessing\q2_final_labels.py
```

| File | Contents |
|---|---|
| `q2_agreement.txt` | Fleiss' and Cohen's kappa, for all raters and for the final raters |
| `q2_labels_merged.csv` | Every rater's labels side by side |
| `q2_final_labels.csv` | Final labels by majority vote, with each vote and how it was decided |
| `q2_final_summary.txt` | Counts of unanimous, majority, and random decisions |
