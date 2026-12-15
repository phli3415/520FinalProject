"""Shared loading of the Q2 rater sheets in DataProcessing/LabeledData/."""
import csv
import io
from pathlib import Path

import openpyxl

HERE = Path(__file__).resolve().parent
LABELED = HERE / "LabeledData"
OUTPUT = HERE / "output"

# Rater name -> sheet file.
RATER_FILES = {
    "Jasper": "q2_labels_rater_Jasper.csv",
    "Shahoj": "Shahoj_q2_labels.csv",
    "Patrick": "Patrick Li Q2 Label - Sheet1.csv",
    "Swagat": "520_Skill_Annotation_Swagat.xlsx",
}

# Raters whose labels decide the final labels. Patrick's labels are excluded:
# his purpose labels agreed with each other rater at kappa 0.21, against 0.76
# to 0.87 among the other three, and his sheet has no context labels.
FINAL_RATERS = ["Jasper", "Shahoj", "Swagat"]

PURPOSE_CODES = {
    "code_implementation", "code_review", "testing_debugging", "security",
    "version_control", "release_ops", "planning", "writing_content",
    "research_analysis", "tool_integration", "agent_meta", "domain_guidance", "other",
}
CONTEXT_CODES = {"operational", "distribution", "personal_config"}
CODES = {"purpose": PURPOSE_CODES, "context": CONTEXT_CODES}


def read_rows(path):
    if path.suffix == ".xlsx":
        sheet = openpyxl.load_workbook(path, read_only=True, data_only=True).worksheets[0]
        header, *body = sheet.iter_rows(values_only=True)
        return [{h: ("" if v is None else str(v)) for h, v in zip(header, r)} for r in body if any(r)]
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))


def read_sheet(path):
    """Return {sample_id: {"purpose", "context", "notes"}} from either sheet layout."""
    rows = read_rows(path)
    if "sample_id" in rows[0]:
        return {r["sample_id"]: {k: (r.get(k) or "").strip() for k in ("purpose", "context", "notes")}
                for r in rows}
    # Google Sheets export: the original template row was pasted into one
    # "comment" cell and the purpose code into "label". There is no context.
    sheet = {}
    for r in rows:
        original = next(csv.reader(io.StringIO(r["comment"])))
        sheet[original[0]] = {"purpose": r["label"].strip(), "context": "", "notes": ""}
    return sheet


def load_sample():
    """All 330 sample rows, keyed by sample_id."""
    rows = csv.DictReader(open(OUTPUT / "q2_sample.csv", encoding="utf-8-sig"))
    return {r["sample_id"]: r for r in rows}


def labeling_ids():
    return [sid for sid, r in load_sample().items() if r["phase"] == "labeling"]


def load_sheets():
    return {name: read_sheet(LABELED / file) for name, file in RATER_FILES.items()}
