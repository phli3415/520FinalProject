"""
Reproduce the RQ2 descriptive statistics, purpose-context association, and figures.

Run from the repository root:
    python DataProcessing/analyze_q2.py

Input:
    DataProcessing/output/q2_final_labels.csv

Outputs:
    DataProcessing/output/tables/q2_purpose_frequency.csv
    DataProcessing/output/tables/q2_context_frequency.csv
    DataProcessing/output/tables/q2_purpose_context_counts_top6.csv
    DataProcessing/output/tables/q2_purpose_context_row_percent_top6.csv
    DataProcessing/output/figures/fig_q2_purpose_distribution.png
    DataProcessing/output/figures/fig_q2_context_distribution.png
    DataProcessing/output/figures/fig_q2_purpose_context_heatmap.png
    DataProcessing/output/q2_analysis_summary.txt

Inter-rater agreement is calculated separately by q2_agreement.py.
"""

from __future__ import annotations

from pathlib import Path
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency
from statsmodels.stats.proportion import proportion_confint


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "DataProcessing" / "output" / "q2_final_labels.csv"
OUTPUT = ROOT / "DataProcessing" / "output"
TABLES = OUTPUT / "tables"
FIGURES = OUTPUT / "figures"

PURPOSE_ORDER = [
    "code_implementation",
    "tool_integration",
    "research_analysis",
    "testing_debugging",
    "agent_meta",
    "writing_content",
    "domain_guidance",
    "code_review",
    "planning",
    "release_ops",
    "version_control",
    "other",
    "security",
]
CONTEXT_ORDER = ["operational", "distribution", "personal_config"]
TOP_SIX_PURPOSES = PURPOSE_ORDER[:6]

PURPOSE_DISPLAY = {
    "code_implementation": "Code implementation",
    "tool_integration": "Tool integration",
    "research_analysis": "Research analysis",
    "testing_debugging": "Testing/debugging",
    "agent_meta": "Agent meta",
    "writing_content": "Writing content",
    "domain_guidance": "Domain guidance",
    "code_review": "Code review",
    "planning": "Planning",
    "release_ops": "Release ops",
    "version_control": "Version control",
    "other": "Other",
    "security": "Security",
}
CONTEXT_DISPLAY = {
    "operational": "Operational",
    "distribution": "Distribution",
    "personal_config": "Personal configuration",
}


def wilson_interval(successes: int, total: int) -> tuple[float, float]:
    """Return a 95% Wilson score interval for a binomial proportion."""
    low, high = proportion_confint(
        count=successes, nobs=total, alpha=0.05, method="wilson"
    )
    return float(low), float(high)


def frequency_table(
    labels: pd.Series,
    category_order: list[str],
    display_names: dict[str, str],
    dimension: str,
) -> pd.DataFrame:
    """Create counts, percentages, and 95% Wilson intervals."""
    total = len(labels)
    counts = labels.value_counts().reindex(category_order, fill_value=0)

    rows = []
    for category in category_order:
        count = int(counts[category])
        lower, upper = wilson_interval(count, total)
        rows.append(
            {
                "category": category,
                "category_display": display_names[category],
                "count": count,
                "percent": count / total * 100,
                "ci_95_lower": lower * 100,
                "ci_95_upper": upper * 100,
                "total": total,
                "dimension": dimension,
            }
        )
    return pd.DataFrame(rows)


def save_distribution_chart(
    table: pd.DataFrame,
    title: str,
    output_path: Path,
    show_confidence_intervals: bool,
) -> None:
    """Save a horizontal bar chart, optionally showing Wilson intervals."""
    labels = table["category_display"].tolist()
    percentages = table["percent"].to_numpy()
    positions = np.arange(len(labels))

    fig, ax = plt.subplots(figsize=(10, max(5, len(labels) * 0.43)))

    if show_confidence_intervals:
        lower_errors = percentages - table["ci_95_lower"].to_numpy()
        upper_errors = table["ci_95_upper"].to_numpy() - percentages
        ax.barh(
            positions,
            percentages,
            xerr=np.vstack([lower_errors, upper_errors]),
            capsize=3,
        )
        ax.set_xlabel("Skills (%) with 95% Wilson confidence intervals")
    else:
        ax.barh(positions, percentages)
        ax.set_xlabel("Skills (%)")

    ax.set_yticks(positions, labels)
    ax.invert_yaxis()
    ax.set_title(title)
    ax.grid(axis="x", alpha=0.25)
    ax.set_axisbelow(True)
    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    if not INPUT.exists():
        raise FileNotFoundError(
            f"Input file not found: {INPUT}\n"
            "Run this script from the repository checkout after generating "
            "q2_final_labels.csv."
        )

    TABLES.mkdir(parents=True, exist_ok=True)
    FIGURES.mkdir(parents=True, exist_ok=True)

    data = pd.read_csv(INPUT)

    required_columns = [
        "sample_id",
        "purpose_final",
        "context_final",
    ]
    missing_columns = sorted(set(required_columns) - set(data.columns))
    if missing_columns:
        raise ValueError(f"Missing required columns: {missing_columns}")

    if len(data) != 300:
        raise ValueError(f"Expected 300 annotated skills; found {len(data)}.")

    if data["sample_id"].duplicated().any():
        raise ValueError("Duplicate sample_id values found.")

    if data[["purpose_final", "context_final"]].isna().any().any():
        raise ValueError("Missing final purpose or context labels found.")

    for column, allowed_values in [
        ("purpose_final", PURPOSE_ORDER),
        ("context_final", CONTEXT_ORDER),
    ]:
        unexpected = sorted(set(data[column]) - set(allowed_values))
        if unexpected:
            raise ValueError(
                f"Unexpected label(s) in {column}: {unexpected}"
            )

    # 1. Purpose and repository-context distributions.
    purpose_table = frequency_table(
        data["purpose_final"],
        PURPOSE_ORDER,
        PURPOSE_DISPLAY,
        "purpose",
    )
    context_table = frequency_table(
        data["context_final"],
        CONTEXT_ORDER,
        CONTEXT_DISPLAY,
        "context",
    )

    purpose_table.to_csv(TABLES / "q2_purpose_frequency.csv", index=False)
    context_table.to_csv(TABLES / "q2_context_frequency.csv", index=False)

    # 2. Purpose-by-context association for the six most frequent purposes.
    top_six = data[data["purpose_final"].isin(TOP_SIX_PURPOSES)].copy()

    counts = pd.crosstab(
        top_six["purpose_final"],
        top_six["context_final"],
    ).reindex(
        index=TOP_SIX_PURPOSES,
        columns=CONTEXT_ORDER,
        fill_value=0,
    )

    row_percentages = counts.div(counts.sum(axis=1), axis=0) * 100

    counts.index = [PURPOSE_DISPLAY[value] for value in counts.index]
    counts.columns = [CONTEXT_DISPLAY[value] for value in counts.columns]
    row_percentages.index = counts.index
    row_percentages.columns = counts.columns

    counts.to_csv(TABLES / "q2_purpose_context_counts_top6.csv")
    row_percentages.to_csv(
        TABLES / "q2_purpose_context_row_percent_top6.csv"
    )

    chi_square, p_value, degrees_freedom, expected = chi2_contingency(
        counts.to_numpy(),
        correction=False,
    )
    cross_tab_n = int(counts.to_numpy().sum())
    denominator = cross_tab_n * min(
        counts.shape[0] - 1,
        counts.shape[1] - 1,
    )
    cramers_v = math.sqrt(chi_square / denominator)
    expected_below_5 = int((expected < 5).sum())
    expected_below_1 = int((expected < 1).sum())

    # 3. Figures.
    save_distribution_chart(
        purpose_table,
        "Purpose categories of the 300 annotated skills",
        FIGURES / "fig_q2_purpose_distribution.png",
        show_confidence_intervals=True,
    )
    save_distribution_chart(
        context_table,
        "Repository context of the 300 annotated skills",
        FIGURES / "fig_q2_context_distribution.png",
        show_confidence_intervals=True,
    )

    fig, ax = plt.subplots(figsize=(8, 6))
    heatmap = ax.imshow(counts.to_numpy(), aspect="auto")
    ax.set_xticks(
        np.arange(len(counts.columns)),
        counts.columns,
        rotation=20,
        ha="right",
    )
    ax.set_yticks(np.arange(len(counts.index)), counts.index)
    ax.set_title(
        "Purpose by repository context\n"
        "(six most frequent purpose categories)"
    )
    ax.set_xlabel("Repository context")
    ax.set_ylabel("Purpose")

    for row in range(counts.shape[0]):
        for column in range(counts.shape[1]):
            ax.text(
                column,
                row,
                str(int(counts.iloc[row, column])),
                ha="center",
                va="center",
            )

    fig.colorbar(heatmap, ax=ax, label="Number of skills")
    fig.tight_layout()
    fig.savefig(
        FIGURES / "fig_q2_purpose_context_heatmap.png",
        dpi=300,
        bbox_inches="tight",
    )
    plt.close(fig)

    # 4. Human-readable summary.
    purpose_text = purpose_table[
        ["category_display", "count", "percent", "ci_95_lower", "ci_95_upper"]
    ].to_string(
        index=False,
        formatters={
            "percent": "{:.2f}".format,
            "ci_95_lower": "{:.2f}".format,
            "ci_95_upper": "{:.2f}".format,
        },
    )
    context_text = context_table[
        ["category_display", "count", "percent", "ci_95_lower", "ci_95_upper"]
    ].to_string(
        index=False,
        formatters={
            "percent": "{:.2f}".format,
            "ci_95_lower": "{:.2f}".format,
            "ci_95_upper": "{:.2f}".format,
        },
    )

    summary = [
        "RQ2 reproducibility analysis",
        "============================",
        f"Input: {INPUT.relative_to(ROOT)}",
        f"Annotated skills: {len(data)}",
        "",
        "Purpose category frequencies",
        "-----------------------------",
        purpose_text,
        "",
        "Repository-context frequencies",
        "-------------------------------",
        context_text,
        "",
        "Purpose x context: six most frequent purposes",
        "----------------------------------------------",
        f"N = {cross_tab_n}",
        counts.to_string(),
        f"Pearson chi-square = {chi_square:.6f}",
        f"Degrees of freedom = {degrees_freedom}",
        f"p-value = {p_value:.9g}",
        f"Cramer's V = {cramers_v:.6f}",
        f"Expected cells below 5 = {expected_below_5}/{expected.size}",
        f"Expected cells below 1 = {expected_below_1}/{expected.size}",
        "",
        "Note: Inter-rater agreement is calculated separately by "
        "DataProcessing/q2_agreement.py.",
        "Frequency tables and the purpose-context association use final labels.",
    ]

    summary_path = OUTPUT / "q2_analysis_summary.txt"
    summary_path.write_text("\n".join(summary) + "\n", encoding="utf-8")

    print("\n".join(summary))
    print("\nGenerated tables:", TABLES)
    print("Generated figures:", FIGURES)
    print("Generated summary:", summary_path)


if __name__ == "__main__":
    main()
