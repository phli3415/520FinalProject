"""Load the downloaded Parquet files into DB/gitskills.duckdb and verify row counts."""
import time
from pathlib import Path

import duckdb

DB_DIR = Path(__file__).resolve().parents[1]
RAW = (DB_DIR / "raw" / "data").as_posix()
TMP = (DB_DIR / "duckdb_tmp").as_posix()

# Row counts published on the dataset card.
EXPECTED = {
    "mining_runs": 7,
    "repos": 282_200,
    "artifacts": 3_797_117,
    "artifact_siblings": 7_264_865,
}

con = duckdb.connect((DB_DIR / "gitskills.duckdb").as_posix())
con.execute(f"SET temp_directory = '{TMP}'")
con.execute("SET memory_limit = '4GB'")
con.execute("SET threads = 4")
con.execute("SET preserve_insertion_order = false")

for table, expected in EXPECTED.items():
    start = time.time()
    con.execute(
        f"CREATE OR REPLACE TABLE {table} AS "
        f"SELECT * FROM read_parquet('{RAW}/{table}/*.parquet')"
    )
    rows = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    status = "OK" if rows == expected else f"MISMATCH (expected {expected:,})"
    print(f"{table}: {rows:,} rows in {time.time() - start:.0f}s {status}", flush=True)
    if rows != expected:
        raise SystemExit(1)

con.execute("CHECKPOINT")
con.close()
print("done", flush=True)
