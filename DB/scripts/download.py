"""Download the GitSkills Parquet files. Safe to re-run: finished files are skipped."""
from pathlib import Path

from huggingface_hub import snapshot_download

DB_DIR = Path(__file__).resolve().parents[1]
REVISION = "ebab17454a7c236f8f26b183567f1a126f42e3f8"  # pinned so reruns get the same data

path = snapshot_download(
    repo_id="mvaccargiu/gitskills",
    repo_type="dataset",
    revision=REVISION,
    allow_patterns=["data/**/*.parquet", "README.md"],
    local_dir=DB_DIR / "raw",
    max_workers=4,
)
print("done:", path, flush=True)
