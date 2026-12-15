"""Compute inter-rater agreement for the Q2 labels (Q2Plan.txt, Section 4).

Reports agreement twice: for every rater, and for the final raters whose
labels decide the final labels (FINAL_RATERS in q2_labels.py). Both versions
belong in the paper.

Outputs (DataProcessing/output/):
  q2_labels_merged.csv     one row per skill with every rater's labels
  q2_agreement.txt         kappa values, per-category agreement, and checks
"""
import csv
from collections import Counter
from itertools import combinations

import numpy as np
from statsmodels.stats.inter_rater import aggregate_raters, fleiss_kappa

from q2_labels import CODES, FINAL_RATERS, OUTPUT, labeling_ids, load_sheets


def cohen_kappa(a, b):
    n = len(a)
    observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    expected = sum(ca[k] * cb[k] for k in set(ca) | set(cb)) / n**2
    return (observed - expected) / (1 - expected)


def fleiss(labels_by_item):
    table, _ = aggregate_raters(np.array(labels_by_item, dtype=object))
    return fleiss_kappa(table, method="fleiss")


def agreement(field, codes, raters):
    lines = [f"{field.upper()} ({len(raters)} raters: {', '.join(raters)})"]
    if len(raters) < 2:
        return lines + ["  Not enough complete raters to compute agreement.", ""]
    items = [[sheets[n][i][field] for n in raters] for i in expected_ids]

    lines.append(f"  Fleiss' kappa:          {fleiss(items):.3f}")
    for a, b in combinations(raters, 2):
        k = cohen_kappa([sheets[a][i][field] for i in expected_ids],
                        [sheets[b][i][field] for i in expected_ids])
        lines.append(f"  Cohen's kappa {a}-{b}: {k:.3f}")
    all_agree = sum(len(set(x)) == 1 for x in items)
    lines.append(f"  All raters agree:       {all_agree} of {len(items)} ({100 * all_agree / len(items):.1f}%)")

    # Per-category kappa: Fleiss' kappa on "this category" vs "any other".
    lines.append("")
    lines.append(f"  {'category':<22}{'uses':>7}{'all agree':>11}{'kappa':>9}")
    usage = Counter(v for x in items for v in x)
    for cat in sorted(codes, key=lambda c: -usage[c]):
        if not usage[cat]:
            lines.append(f"  {cat:<22}{0:>7}{'-':>11}{'-':>9}")
            continue
        binary = [[v == cat for v in x] for x in items]
        touched = [x for x in items if cat in x]
        agree = sum(all(v == cat for v in x) for x in touched)
        lines.append(f"  {cat:<22}{usage[cat]:>7}{f'{agree}/{len(touched)}':>11}{fleiss(binary):>9.3f}")

    # The pairs of categories that raters confuse most often.
    confusions = Counter()
    for x in items:
        for a, b in combinations(sorted(x), 2):
            if a != b:
                confusions[(a, b)] += 1
    lines.append("")
    lines.append("  Most frequent disagreements (rater pairs per skill)")
    for (a, b), n in confusions.most_common(8):
        lines.append(f"    {a} / {b}: {n}")
    return lines + [""]


expected_ids = labeling_ids()
sheets = load_sheets()

lines = ["Q2 inter-rater agreement", "========================", ""]
lines.append("Sheets")
problems = 0
for name, sheet in sheets.items():
    missing = set(expected_ids) - set(sheet)
    extra = set(sheet) - set(expected_ids)
    lines.append(f"  {name:<10} {len(sheet)} skills, {len(missing)} missing, {len(extra)} unexpected")
    problems += len(missing) + len(extra)
    for field, codes in CODES.items():
        values = [sheet[i][field] for i in expected_ids if i in sheet]
        if not any(values):
            lines.append(f"             {field}: not labeled")
            continue
        invalid = Counter(v for v in values if v not in codes)
        if invalid:
            lines.append(f"             {field}: invalid or empty values {dict(invalid)}")
            problems += sum(invalid.values())
lines.append("")

for title, pool in [("ALL RATERS", list(sheets)), ("FINAL RATERS", FINAL_RATERS)]:
    lines += [title, "-" * len(title), ""]
    for field, codes in CODES.items():
        raters = [n for n in pool if all(sheets[n].get(i, {}).get(field) in codes for i in expected_ids)]
        lines += agreement(field, codes, raters)

merged = []
for sid in expected_ids:
    row = {"sample_id": sid}
    for name, sheet in sheets.items():
        for field in ("purpose", "context", "notes"):
            row[f"{field}_{name}"] = sheet.get(sid, {}).get(field, "")
    merged.append(row)

with open(OUTPUT / "q2_labels_merged.csv", "w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(merged[0]))
    writer.writeheader()
    writer.writerows(merged)

lines.append(f"Sheet problems: {problems}")
(OUTPUT / "q2_agreement.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
