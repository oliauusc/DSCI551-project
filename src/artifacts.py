"""Central artifact-path discovery for the notebook-generated evidence.

Supports both layouts the team uses:
  - the repository's curated `artifacts/{results,figures,query_plans,metadata}`
  - the notebook's numbered Drive folders (09_results_tables, 06_report_figures,
    07_query_plans, 10_metadata)

The first existing candidate directory wins; nothing is hard-coded to an
absolute path. Missing optional artifacts are reported, never fatal.
"""
from __future__ import annotations

import pandas as pd

from src.config import ARTIFACTS_ROOT

FOLDER_CANDIDATES = {
    "results": ["results", "../09_results_tables"],
    "figures": ["figures", "../06_report_figures"],
    "query_plans": ["query_plans", "../07_query_plans"],
    "metadata": ["metadata", "../10_metadata"],
}

PERFORMANCE_TABLE = "table_performance_experiments.csv"
EQUIVALENCE_TABLE = "table_experiment_result_equivalence.csv"
PERFORMANCE_FIGURE = "fig_performance_comparison.png"
ER_FIGURE = "fig_er_diagram.png"

# The notebook exports eight Experiment A rows (tight + loose x four designs)
# and four Experiment B rows.
EXPECTED_ROW_COUNTS = {"A": 8, "B": 4}
EXPECTED_TOTAL_ROWS = 12


def artifact_dir(kind: str):
    """First existing candidate directory for a logical artifact group."""
    root = ARTIFACTS_ROOT
    for candidate in FOLDER_CANDIDATES[kind]:
        path = (root / candidate).resolve()
        if path.is_dir():
            return path
    return None


def artifact_path(kind: str, filename: str):
    directory = artifact_dir(kind)
    if directory is None:
        return None
    path = directory / filename
    return path if path.is_file() else None


def load_table(filename: str, kind: str = "results"):
    """Read an exported CSV table, or None when the artifact is absent."""
    path = artifact_path(kind, filename)
    if path is None:
        return None
    return pd.read_csv(path)


def find_figure(filename: str):
    return artifact_path("figures", filename)


def plan_excerpts() -> list:
    """All saved EXPLAIN ANALYZE text files, sorted (label, path) pairs."""
    directory = artifact_dir("query_plans")
    if directory is None:
        return []
    return sorted((p.name, p) for p in directory.glob("*_explain_analyze.txt"))


def validate_performance_table(perf: pd.DataFrame) -> dict:
    """Check the exported experiment table for shape and duplicate rows.

    Returns a dict with `valid`, per-experiment counts, duplicate rows, and
    human-readable messages for the Physical Design page. Duplicates are
    reported, never silently averaged.
    """
    messages: list[str] = []
    key = ["experiment", "condition", "design"]
    duplicate_mask = perf.duplicated(subset=key, keep=False)
    duplicates = perf.loc[duplicate_mask].sort_values(key)

    counts = perf.groupby("experiment").size().to_dict()
    for experiment, expected in EXPECTED_ROW_COUNTS.items():
        actual = int(counts.get(experiment, 0))
        if actual != expected:
            messages.append(
                f"Experiment {experiment}: found {actual} rows, expected {expected}."
            )
    unexpected = set(counts) - set(EXPECTED_ROW_COUNTS)
    if unexpected:
        messages.append(f"Unexpected experiment labels: {sorted(unexpected)}.")

    if duplicates.empty:
        if len(perf) != EXPECTED_TOTAL_ROWS:
            messages.append(
                f"Table has {len(perf)} rows; the final run exported exactly "
                f"{EXPECTED_TOTAL_ROWS} (8 for Experiment A, 4 for Experiment B)."
            )
    else:
        messages.append(
            f"{int(duplicate_mask.sum())} rows share a duplicate "
            "(experiment, condition, design) key; timings below are NOT averaged."
        )
        if len(perf.drop_duplicates(subset=key)) == EXPECTED_TOTAL_ROWS:
            messages.append("Unique keys match the expected 12 designs.")

    return {
        "valid": duplicates.empty and len(perf) == EXPECTED_TOTAL_ROWS,
        "total_rows": len(perf),
        "unique_rows": int(len(perf.drop_duplicates(subset=key))),
        "counts": {k: int(v) for k, v in counts.items()},
        "duplicates": duplicates,
        "messages": messages,
    }
