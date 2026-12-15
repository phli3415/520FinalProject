"""Decide the final Q2 labels by majority vote (Q2Plan.txt, Section 5).

Each skill takes the label chosen by most of FINAL_RATERS. When every rater
chose a different label, one of their labels is drawn at random. The draw uses
a fixed seed, so the same label is drawn on every run, and each such skill is
flagged.

Outputs (DataProcessing/output/):
  q2_final_labels.csv    one row per skill with final labels and votes
  q2_final_summary.txt   counts of unanimous, majority, and random decisions
"""
import csv
import random
from collections import Counter

from q2_labels import CODES, FINAL_RATERS, OUTPUT, labeling_ids, load_sample, load_sheets

SEED = 520

sample = load_sample()
sheets = load_sheets()
rng = random.Random(SEED)

rows = []
decisions = {field: Counter() for field in CODES}
for sid in labeling_ids():
    s = sample[sid]
    row = {"sample_id": sid, "repo_full_name": s["repo_full_name"], "name": s["name"],
           "description": s["description"]}
    for field, codes in CODES.items():
        votes = [sheets[n][sid][field] for n in FINAL_RATERS]
        assert all(v in codes for v in votes), (sid, field, votes)
        counts = Counter(votes)
        top = counts.most_common(1)[0][1]
        if top == 1:
            final = rng.choice(sorted(counts))
            decision = "random"
        else:
            final = counts.most_common(1)[0][0]
            decision = "unanimous" if top == len(votes) else "majority"
        decisions[field][decision] += 1
        row[f"{field}_final"] = final
        row[f"{field}_decision"] = decision
        for name, vote in zip(FINAL_RATERS, votes):
            row[f"{field}_{name}"] = vote
    rows.append(row)

with open(OUTPUT / "q2_final_labels.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

lines = ["Q2 final labels", "===============", "",
         f"Raters: {', '.join(FINAL_RATERS)}",
         f"Rule: majority vote; when all raters differ, random draw (seed {SEED})", ""]
for field in CODES:
    lines.append(field.upper())
    for decision in ("unanimous", "majority", "random"):
        lines.append(f"  {decision:<10} {decisions[field][decision]:>4}")
    lines.append("  Final label counts")
    for label, n in Counter(r[f"{field}_final"] for r in rows).most_common():
        lines.append(f"    {label:<22}{n:>4}")
    lines.append("")
(OUTPUT / "q2_final_summary.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
