"""Build the Q1 analysis tables described in Q1Plan.txt, Section 3.

Outputs (DataProcessing/output/):
  q1_repo_adoption.parquet            one row per adopting repository (main table)
  q1_repo_adoption_all_paths.parquet  earliest date over all skill paths (robustness)
  q1_language_baseline.csv            language groups across all 282,200 repositories
  q1_history_exclusion_check.csv      repositories with vs without canonical history
  q1_summary.txt                      sample funnel and checks against the plan
"""
from common import OUTPUT, Report, connect, count

RELEASE = "2025-10-01"
WINDOW_END = "2026-07-01"

LANGUAGE_GROUP = """
    CASE
      WHEN nullif(language, '') IS NULL THEN 'unlabeled'
      WHEN language IN ('TypeScript', 'Python', 'JavaScript', 'Shell', 'HTML',
                        'Rust', 'Go', 'C#', 'Java') THEN language
      ELSE 'other'
    END
"""

# Model variables from Q1Plan.txt, Step 3.10. NOASSERTION means a license file
# exists that GitHub could not identify, so it counts as having a license.
REPO_VARIABLES = f"""
    {LANGUAGE_GROUP} AS language_group,
    ln(r.stars + 1) AS log_stars,
    ln(r.forks + 1) AS log_forks,
    date_diff('day', CAST(r.created_at AS TIMESTAMPTZ), TIMESTAMPTZ '{RELEASE}') AS repo_age_days_at_release,
    nullif(r.license, '') IS NOT NULL AS has_license
"""

con = connect()
OUTPUT.mkdir(exist_ok=True)
report = Report("Q1 data processing summary")

report.text("Sample funnel (Q1Plan.txt, Section 3)")
report.check("All repositories", count(con, "SELECT * FROM repos"), 282_200)
report.check(
    "Has at least one canonical file",
    count(con, "SELECT DISTINCT repo_full_name FROM artifacts WHERE location_class = 'canonical'"),
    67_168,
)
report.check(
    "Has commit history for a canonical file",
    count(con, """SELECT DISTINCT repo_full_name FROM artifacts
                  WHERE location_class = 'canonical' AND first_commit_at IS NOT NULL"""),
    58_561,
)

# Steps 3.1 to 3.7: repository-level adoption dates under .claude/skills/.
con.execute(f"""
CREATE TEMP TABLE repo_adoption AS
WITH canonical AS (
  SELECT repo_full_name,
         count(*) AS canonical_files,
         count(first_commit_at) AS canonical_files_with_history,
         CAST(min(first_commit_at) AS TIMESTAMPTZ) AS adopted_at
  FROM artifacts
  WHERE location_class = 'canonical'
  GROUP BY 1
  HAVING count(first_commit_at) > 0
), totals AS (
  SELECT repo_full_name, count(*) AS total_files
  FROM artifacts
  GROUP BY 1
)
SELECT c.*, t.total_files, r.language, r.stars, r.forks, r.license,
       CAST(r.created_at AS TIMESTAMPTZ) AS repo_created_at,
       CAST(r.pushed_at AS TIMESTAMPTZ) AS repo_pushed_at,
       c.canonical_files = c.canonical_files_with_history AS full_history,
       t.total_files > 100 AS is_large_repo,
       date_diff('second', CAST(r.created_at AS TIMESTAMPTZ), c.adopted_at) / 86400.0
         AS days_from_creation,
       CASE
         WHEN c.adopted_at < CAST(r.created_at AS TIMESTAMPTZ) - INTERVAL 1 DAY
           THEN 'ambiguous'
         WHEN c.adopted_at <= CAST(r.created_at AS TIMESTAMPTZ) + INTERVAL 7 DAY
           THEN 'new_repo'
         ELSE 'existing_repo'
       END AS adopter_type,
       CASE
         WHEN c.adopted_at < '2026-02-01' THEN 'early'
         WHEN c.adopted_at < '2026-04-01' THEN 'middle'
         ELSE 'late'
       END AS period,
       strftime(c.adopted_at, '%Y-%m') AS adoption_month,
       CAST(r.created_at AS TIMESTAMPTZ) < TIMESTAMPTZ '{RELEASE}' AS created_before_release,
       NOT (t.total_files > 100) AS in_q1a_main,
       NOT (t.total_files > 100)
         AND CAST(r.created_at AS TIMESTAMPTZ) < TIMESTAMPTZ '{RELEASE}' AS in_q1b_sample,
       {REPO_VARIABLES}
FROM canonical c
JOIN totals t USING (repo_full_name)
JOIN repos r ON r.full_name = c.repo_full_name
WHERE r.created_at IS NOT NULL
  AND c.adopted_at >= '{RELEASE}'
  AND c.adopted_at <  '{WINDOW_END}'
""")

report.check(
    "Adopted 2025-10-01 to 2026-06-30 (UTC)",
    count(con, f"""SELECT repo_full_name, CAST(min(first_commit_at) AS TIMESTAMPTZ) AS a
                   FROM artifacts WHERE location_class = 'canonical'
                   GROUP BY 1 HAVING a >= '{RELEASE}' AND a < '{WINDOW_END}'"""),
    52_075,
)
report.check("Has repository metadata", count(con, "SELECT * FROM repo_adoption"), 52_068)
report.check("Has 100 files or fewer (Q1a main sample)",
             count(con, "SELECT * FROM repo_adoption WHERE in_q1a_main"), 51_410)
report.check("Created before 2025-10-01 (Q1b sample)",
             count(con, "SELECT * FROM repo_adoption WHERE in_q1b_sample"), 11_323)

report.text()
report.text("Adopter types (Step 3.7, all 52,068 repositories)")
for adopter_type, expected in [("new_repo", 22_643), ("existing_repo", 26_789), ("ambiguous", 2_636)]:
    report.check(adopter_type,
                 count(con, f"SELECT * FROM repo_adoption WHERE adopter_type = '{adopter_type}'"),
                 expected)

report.text()
report.text("Q1b periods (Step 3.9)")
for period, expected in [("early", 1_743), ("middle", 3_586), ("late", 5_994)]:
    report.check(period,
                 count(con, f"SELECT * FROM repo_adoption WHERE in_q1b_sample AND period = '{period}'"),
                 expected)

report.text()
report.text("Robustness subsets (Section 6)")
report.check("full_history = true in the date window",
             count(con, "SELECT * FROM repo_adoption WHERE full_history"), 45_507)

# Section 6: earliest date over every skill path, for the all-paths and
# all-files-covered checks. Dates here are upper bounds.
con.execute(f"""
CREATE TEMP TABLE repo_adoption_all_paths AS
WITH files AS (
  SELECT repo_full_name,
         count(*) AS total_files,
         count(first_commit_at) AS files_with_history,
         CAST(min(first_commit_at) AS TIMESTAMPTZ) AS earliest_any_path_at
  FROM artifacts
  GROUP BY 1
  HAVING count(first_commit_at) > 0
)
SELECT f.*,
       f.total_files = f.files_with_history AS all_files_history,
       f.total_files > 100 AS is_large_repo,
       f.earliest_any_path_at >= '{RELEASE}' AND f.earliest_any_path_at < '{WINDOW_END}' AS in_window,
       strftime(f.earliest_any_path_at, '%Y-%m') AS adoption_month,
       r.language, r.stars, r.forks, r.license,
       CAST(r.created_at AS TIMESTAMPTZ) AS repo_created_at,
       {REPO_VARIABLES}
FROM files f
LEFT JOIN repos r ON r.full_name = f.repo_full_name
""")
report.check("All repositories with any history",
             count(con, "SELECT * FROM repo_adoption_all_paths"), 113_834)
report.check("Repositories with history for every file",
             count(con, "SELECT * FROM repo_adoption_all_paths WHERE all_files_history"), 49_098)

con.execute(f"COPY (SELECT * FROM repo_adoption ORDER BY repo_full_name) "
            f"TO '{(OUTPUT / 'q1_repo_adoption.parquet').as_posix()}' (FORMAT parquet)")
con.execute(f"COPY (SELECT * FROM repo_adoption_all_paths ORDER BY repo_full_name) "
            f"TO '{(OUTPUT / 'q1_repo_adoption_all_paths.parquet').as_posix()}' (FORMAT parquet)")

# Step 4.4: language shares of all repositories, the baseline for Table 1.
con.execute(f"""
COPY (
  SELECT {LANGUAGE_GROUP} AS language_group,
         count(*) AS repositories,
         round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS share_pct
  FROM repos GROUP BY 1 ORDER BY 2 DESC
) TO '{(OUTPUT / 'q1_language_baseline.csv').as_posix()}' (HEADER)
""")

# Step 3.3: compare repositories kept and excluded for missing history.
con.execute(f"""
COPY (
  WITH g AS (
    SELECT repo_full_name, count(first_commit_at) > 0 AS has_history
    FROM artifacts WHERE location_class = 'canonical' GROUP BY 1
  )
  SELECT CASE WHEN has_history THEN 'with_history' ELSE 'without_history' END AS group_name,
         count(*) AS repositories,
         round(100.0 * avg(CASE WHEN r.stars >= 10 THEN 1 ELSE 0 END), 1) AS pct_10plus_stars,
         round(100.0 * avg(CASE WHEN CAST(r.created_at AS TIMESTAMPTZ) < TIMESTAMPTZ '{RELEASE}'
                                THEN 1 ELSE 0 END), 1) AS pct_created_before_release
  FROM g JOIN repos r ON r.full_name = g.repo_full_name
  GROUP BY 1 ORDER BY 1
) TO '{(OUTPUT / 'q1_history_exclusion_check.csv').as_posix()}' (HEADER)
""")

report.text()
report.text("Not produced: activity (Step 5.3) needs the optional GitHub GraphQL script.")
report.save(OUTPUT / "q1_summary.txt")
print(f"\nmismatches: {report.mismatches}")
