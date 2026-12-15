"""Draw the figures for the Problem and Design parts of the slides.

Outputs (DataProcessing/output/figures/):
  fig_pipeline.png          processing pipeline
  fig_history_coverage.png  share of distinct skill files with commit history, by location
  fig_q1_funnel.png         RQ1 sample funnel
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from common import OUTPUT, connect

FIGURES = OUTPUT / "figures"
SERIES = "#257de0"
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e6e6e6"
SURFACE = "#ffffff"

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 15,
    "text.color": TEXT,
    "axes.labelcolor": TEXT_2,
    "axes.edgecolor": GRID,
    "xtick.color": TEXT_2,
    "ytick.color": TEXT_2,
    "figure.facecolor": SURFACE,
    "axes.facecolor": SURFACE,
})


def style_axes(ax, value_axis):
    for side in ("top", "right", "left", "bottom"):
        ax.spines[side].set_visible(False)
    ax.grid(axis=value_axis, color=GRID, linewidth=1)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)


def save(fig, name):
    fig.savefig(FIGURES / name, dpi=200, bbox_inches="tight")
    plt.close(fig)
    print("wrote", FIGURES / name)


def pipeline():
    steps = [
        ("Download", "78 Parquet files\n13.4 GB, pinned\ndataset revision"),
        ("Load", "DuckDB database\nrow counts match\nthe dataset card"),
        ("Build", "one analysis table\nper RQ, counts\nchecked vs. plan"),
        ("Analyze", "statistics and\nfigures from\nscripts"),
    ]
    fig, ax = plt.subplots(figsize=(12.4, 3.2))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 3.2)
    ax.axis("off")
    width, gap = 2.4, 0.8
    for i, (title, body) in enumerate(steps):
        x = 0.2 + i * (width + gap)
        ax.add_patch(FancyBboxPatch((x, 0.3), width, 2.6, boxstyle="round,pad=0,rounding_size=0.15",
                                    facecolor="#f2f6fc", edgecolor=SERIES, linewidth=2))
        ax.text(x + width / 2, 2.45, f"{i + 1}. {title}", ha="center", va="center",
                fontsize=17, fontweight="bold", color=TEXT)
        ax.text(x + width / 2, 1.3, body, ha="center", va="center", fontsize=13.5,
                color=TEXT_2, linespacing=1.5)
        if i < len(steps) - 1:
            ax.add_patch(FancyArrowPatch((x + width + 0.1, 1.6), (x + width + gap - 0.1, 1.6),
                                         arrowstyle="-|>", mutation_scale=22, color=TEXT_2, linewidth=2))
    save(fig, "fig_pipeline.png")


def history_coverage(con):
    rows = con.execute("""
        SELECT location_class,
               100.0 * count(first_commit_at) / count(*) AS pct,
               count(*) AS n
        FROM artifacts WHERE dedup_primary = 1
        GROUP BY 1
    """).fetchall()
    names = {"canonical": ".claude/skills/", "skills-dir": "other skills/ folder", "other": "anywhere else"}
    rows = sorted(rows, key=lambda r: r[1])
    fig, ax = plt.subplots(figsize=(9, 3.4))
    bars = ax.barh([names[r[0]] for r in rows], [r[1] for r in rows], color=SERIES, height=0.55)
    for bar, (_, pct, n) in zip(bars, rows):
        ax.text(bar.get_width() + 1.5, bar.get_y() + bar.get_height() / 2,
                f"{pct:.1f}%  (of {n:,} files)", va="center", fontsize=14, color=TEXT)
    ax.set_xlim(0, 135)
    ax.set_xticks([0, 25, 50, 75, 100])
    ax.set_xticklabels(["0%", "25%", "50%", "75%", "100%"])
    ax.set_title("Distinct skill files with commit history, by location", loc="left",
                 fontsize=17, fontweight="bold", pad=14)
    style_axes(ax, "x")
    save(fig, "fig_history_coverage.png")


def q1_funnel(con):
    adoption = (OUTPUT / "q1_repo_adoption.parquet").as_posix()
    canonical_with_history = """SELECT DISTINCT repo_full_name FROM artifacts
                                WHERE location_class = 'canonical' AND first_commit_at IS NOT NULL"""
    steps = [
        ("All repositories", "SELECT * FROM repos"),
        ("Have a file under .claude/skills/",
         "SELECT DISTINCT repo_full_name FROM artifacts WHERE location_class = 'canonical'"),
        ("... with commit history", canonical_with_history),
        ("Adopted Oct 2025 - Jun 2026, with metadata", f"SELECT * FROM '{adoption}'"),
        ("100 skill files or fewer (RQ1a)", f"SELECT * FROM '{adoption}' WHERE in_q1a_main"),
        ("Created before Oct 2025 (RQ1b)", f"SELECT * FROM '{adoption}' WHERE in_q1b_sample"),
    ]
    counts = [con.execute(f"SELECT count(*) FROM ({sql})").fetchone()[0] for _, sql in steps]
    labels = [s[0] for s in steps]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    bars = ax.barh(labels[::-1], counts[::-1], color=SERIES, height=0.6)
    for bar, n in zip(bars, counts[::-1]):
        ax.text(bar.get_width() + 4000, bar.get_y() + bar.get_height() / 2, f"{n:,}",
                va="center", fontsize=14, color=TEXT)
    ax.set_xlim(0, max(counts) * 1.18)
    ax.xaxis.set_major_formatter(lambda v, _: f"{int(v / 1000)}K" if v else "0")
    ax.set_title("RQ1 sample: repositories kept at each step", loc="left",
                 fontsize=17, fontweight="bold", pad=14)
    style_axes(ax, "x")
    save(fig, "fig_q1_funnel.png")
    return dict(zip(labels, counts))


FIGURES.mkdir(parents=True, exist_ok=True)
con = connect()
pipeline()
history_coverage(con)
print(q1_funnel(con))
