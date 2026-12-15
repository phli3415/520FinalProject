"""Shared paths, database connection and checks for the data processing scripts."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / "DB" / "gitskills.duckdb"
OUTPUT = Path(__file__).resolve().parent / "output"


def connect():
    """Open the database read-only. UTC keeps month boundaries identical on every machine."""
    con = duckdb.connect(DB_PATH.as_posix(), read_only=True)
    con.execute("SET TimeZone = 'UTC'")
    con.execute("SET memory_limit = '4GB'")
    con.execute("SET threads = 4")
    return con


def count(con, sql):
    return con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0]


class Report:
    """Collects summary lines and compares counts with the figures in the plan documents."""

    def __init__(self, title):
        self.lines = [title, "=" * len(title), ""]
        self.mismatches = 0

    def check(self, label, actual, expected=None):
        line = f"{label:<60} {actual:>10,}"
        if expected is not None and actual != expected:
            line += f"   MISMATCH (plan: {expected:,})"
            self.mismatches += 1
        self.lines.append(line)
        print(line, flush=True)

    def text(self, line=""):
        self.lines.append(line)
        print(line, flush=True)

    def save(self, path):
        path.write_text("\n".join(self.lines) + "\n", encoding="utf-8")
