"""Build the Q2 labeling sample described in Q2Plan.txt, Section 1.

Outputs (DataProcessing/output/):
  q2_sample.csv                 all 330 sampled skills (30 calibration + 300 labeling)
  q2_skill_texts/<id>.md        full SKILL.md text as collected in July 2026
  q2_labels_rater_YourName.csv  blank template for the 300 labeling skills
  q2_summary.txt                pool funnel and checks against the plan

Ordering uses md5() rather than DuckDB's hash(), whose values may change
between DuckDB versions, so the same 330 skills come out on every machine.
"""
import csv
from urllib.parse import quote

from common import OUTPUT, Report, connect, count

SAMPLE_SIZE = 330
CALIBRATION = 30

con = connect()
OUTPUT.mkdir(exist_ok=True)
texts_dir = OUTPUT / "q2_skill_texts"
texts_dir.mkdir(exist_ok=True)
report = Report("Q2 data processing summary")

eligible = """
  SELECT * FROM artifacts
  WHERE dedup_primary = 1 AND frontmatter_valid = 1
    AND nullif(description, '') IS NOT NULL AND body_chars >= 200
"""
con.execute(f"""
CREATE TEMP TABLE q2_pool AS
WITH base AS (
  SELECT repo_full_name, path, file_sha, name, description, location_class, body_chars,
         row_number() OVER (PARTITION BY name, description ORDER BY md5(file_sha)) AS dup_rank
  FROM ({eligible})
), capped AS (
  SELECT *, row_number() OVER (PARTITION BY repo_full_name ORDER BY md5(file_sha)) AS repo_rank
  FROM base WHERE dup_rank = 1
)
SELECT * FROM capped WHERE repo_rank <= 3
""")

report.text("Sampling pool (Q2Plan.txt, Section 1)")
report.check("Representative, valid front matter, description, body >= 200",
             count(con, eligible), 1_601_100)
report.check("One skill per identical name and description",
             count(con, f"SELECT DISTINCT name, description FROM ({eligible})"), 1_290_583)
report.check("At most 3 skills per repository (sampling pool)",
             count(con, "SELECT * FROM q2_pool"), 398_265)

rows = con.execute(f"""
  SELECT p.repo_full_name, p.path, p.file_sha, p.name, p.description,
         p.location_class, p.body_chars, a.content
  FROM q2_pool p
  JOIN artifacts a ON a.file_sha = p.file_sha AND a.dedup_primary = 1
  ORDER BY md5(p.file_sha || 'q2')
  LIMIT {SAMPLE_SIZE}
""").fetchall()

sample = []
for i, (repo, path, sha, name, description, location, body_chars, content) in enumerate(rows, 1):
    sample_id = f"Q2-{i:03d}"
    (texts_dir / f"{sample_id}.md").write_text(content, encoding="utf-8")
    sample.append({
        "sample_id": sample_id,
        "phase": "calibration" if i <= CALIBRATION else "labeling",
        "repo_full_name": repo,
        "path": path,
        "name": name,
        "description": description,
        "location_class": location,
        "body_chars": body_chars,
        "file_sha": sha,
        "skill_url": f"https://github.com/{repo}/blob/HEAD/{quote(path)}",
        "repo_url": f"https://github.com/{repo}",
        "text_file": f"q2_skill_texts/{sample_id}.md",
    })

# utf-8-sig so Excel shows non-English descriptions correctly.
with open(OUTPUT / "q2_sample.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(sample[0]))
    writer.writeheader()
    writer.writerows(sample)

# Blank template. Each team member copies it and replaces YourName. The 30
# calibration skills stay in q2_sample.csv but are not labeled, because the
# team skipped calibration.
sheet_fields = ["sample_id", "name", "description", "skill_url", "repo_url", "text_file",
                "purpose", "context", "notes"]
labeling = [s for s in sample if s["phase"] == "labeling"]
with open(OUTPUT / "q2_labels_rater_YourName.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=sheet_fields, extrasaction="ignore")
    writer.writeheader()
    writer.writerows({**s, "purpose": "", "context": "", "notes": ""} for s in labeling)

report.text()
report.text("Sample")
report.check("Calibration skills", sum(s["phase"] == "calibration" for s in sample), CALIBRATION)
report.check("Labeling skills", len(labeling), SAMPLE_SIZE - CALIBRATION)
report.check("Distinct repositories in sample", len({s["repo_full_name"] for s in sample}))
for location in ("skills-dir", "canonical", "other"):
    report.check(f"location_class = {location}",
                 sum(s["location_class"] == location for s in sample))
report.save(OUTPUT / "q2_summary.txt")
print(f"\nmismatches: {report.mismatches}")
