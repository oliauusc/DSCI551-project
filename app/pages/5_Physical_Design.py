"""Physical Design — precomputed experiment evidence from the notebook exports.

Everything on this page comes from artifacts/ (exported CSVs, plan texts, and
figures). These are NOT live queries and no DDL is ever executed here.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd
import streamlit as st

from app import ui
from src import artifacts

st.set_page_config(page_title="Physical Design", page_icon="🧪", layout="wide")
st.title("Physical design — index experiments")
st.caption(
    "Precomputed experiment evidence exported by the notebook (artifacts/). "
    "This page validates the exported table, shows timings and plan excerpts, "
    "and reads its interpretation from a small doc file. No database queries "
    "or DDL run here."
)

# ---- Load + validate the experiment table --------------------------------------
perf = artifacts.load_table(artifacts.PERFORMANCE_TABLE)
if perf is None:
    st.warning(
        f"Expected `{{artifacts}}/results/{artifacts.PERFORMANCE_TABLE}`. "
        "Run the notebook's sections 13–14 to export it.",
        title="Performance table missing",
    )
    ui.stop_page()

validation = artifacts.validate_performance_table(perf)

if validation["duplicates"] is not None and not validation["duplicates"].empty:
    st.warning(
        "The exported table contains repeated (experiment, condition, design) "
        "keys. Timings below are shown as exported — nothing is averaged or "
        "deduplicated silently.",
        title="Duplicate experiment rows detected",
    )
    st.dataframe(validation["duplicates"], width="stretch", hide_index=True)
if validation["messages"]:
    for message in validation["messages"]:
        st.warning(message)
else:
    st.success(
        f"Experiment table validated: {validation['total_rows']} rows, "
        f"{validation['unique_rows']} unique designs "
        f"({validation['counts'].get('A', 0)} for Experiment A, "
        f"{validation['counts'].get('B', 0)} for Experiment B)."
    )

# ---- Headline metrics (computed on unique rows only) ---------------------------
unique = perf.drop_duplicates(subset=["experiment", "condition", "design"])
unique = unique.assign(iqr_ms=unique["q3_ms"] - unique["q1_ms"])
speedups = []
for (experiment, condition), group in unique.groupby(["experiment", "condition"]):
    baselines = group[group["design"].str.contains("baseline")]
    if len(baselines):
        baseline_ms = float(baselines.iloc[0]["median_ms"])
        best = group.loc[group["median_ms"].idxmin()]
        speedups.append({
            "experiment": experiment,
            "condition": condition,
            "baseline_ms": round(baseline_ms, 2),
            "best_design": best["design"],
            "best_median_ms": round(float(best["median_ms"]), 2),
            "speedup": round(baseline_ms / float(best["median_ms"]), 1),
            "index_size_mb": float(best["table_index_mb"]),
        })
if speedups:
    st.dataframe(pd.DataFrame(speedups), width="stretch", hide_index=True)
    st.caption("Best design per experiment/condition vs its baseline, from unique rows only.")

# ---- Full table ------------------------------------------------------------------
st.header("All measurements")
st.dataframe(
    unique[[
        "experiment", "condition", "design", "median_ms", "iqr_ms",
        "rows_returned", "table_index_mb",
    ]],
    width="stretch",
    hide_index=True,
    column_config={
        "median_ms": st.column_config.NumberColumn(format="%.2f ms"),
        "iqr_ms": st.column_config.NumberColumn("IQR (q3-q1)", format="%.2f ms"),
        "table_index_mb": st.column_config.NumberColumn("approx. table index MB", format="%.3f"),
    },
)
st.caption(
    "median/q1/q3/min/max are warm-cache timings over 10 repetitions per design. "
    "Every alternative returned an identical result set (result_hash check)."
)

# ---- Result equivalence ----------------------------------------------------------
equivalence = artifacts.load_table(artifacts.EQUIVALENCE_TABLE)
if equivalence is not None:
    st.subheader("Result equivalence")
    st.dataframe(equivalence, width="stretch", hide_index=True)
    if (equivalence["distinct_result_hashes"] == 1).all():
        st.caption("✅ Every design in every condition returned the identical result set.")
    else:
        st.warning("A design changed query results — see distinct_result_hashes above.")

# ---- Saved performance figure ----------------------------------------------------
figure = artifacts.find_figure(artifacts.PERFORMANCE_FIGURE)
if figure is not None:
    st.subheader("Timing comparison figure")
    st.image(figure, caption="Notebook section 14 export.", alt="Bar chart comparing median execution times across index designs")
else:
    st.info(f"Performance figure not found (expected `{artifacts.PERFORMANCE_FIGURE}` under artifacts/figures).")

# ---- Plan excerpts, baseline vs selected side by side ----------------------------
st.header("EXPLAIN ANALYZE — baseline vs selected design")
plans = artifacts.plan_excerpts()
plan_names = [name for name, _ in plans]

side_by_side_pairs = {
    "Experiment A — loose (13.5 ms vs 42.5 ms)": (
        "experiment_a_loose_a0_baseline_explain_analyze.txt",
        "experiment_a_loose_a2_year_admission_explain_analyze.txt",
    ),
    "Experiment A — tight (3.6 ms vs 13.7 ms)": (
        "experiment_a_tight_a0_baseline_explain_analyze.txt",
        "experiment_a_tight_a2_year_admission_explain_analyze.txt",
    ),
    "Experiment B — structural vs selected (3.0 ms vs 42.4 ms)": (
        "experiment_b_b0_structural_cip_index_explain_analyze.txt",
        "experiment_b_b2_reversed_column_order_explain_analyze.txt",
    ),
}
available_pairs = {
    label: pair for label, pair in side_by_side_pairs.items()
    if pair[0] in plan_names and pair[1] in plan_names
}

if available_pairs:
    plan_map = dict(plans)
    chosen_pair_label = st.segmented_control(
        "Condition", list(available_pairs), default=list(available_pairs)[0]
    )
    baseline_name, selected_name = available_pairs[chosen_pair_label]
    left, right = st.columns(2)
    left.caption(f"**Baseline** — `{baseline_name.replace('_explain_analyze.txt', '')}`")
    right.caption(f"**Selected design** — `{selected_name.replace('_explain_analyze.txt', '')}`")
    left.code(plan_map[baseline_name].read_text(), language=None)
    right.code(plan_map[selected_name].read_text(), language=None)
    st.caption(
        "Compare the access method per row (scan type, rows actually read, and "
        "whether a Sort node appears). Full plans are also saved under "
        "artifacts/query_plans/ for every design."
    )
    with st.expander("All saved plans"):
        all_plans = st.selectbox("Plan file", plan_names)
        st.code(plan_map[all_plans].read_text(), language=None)
else:
    st.info("No query-plan exports found under artifacts/query_plans.")

# ---- Selected-design interpretation (easy-to-update doc) ---------------------------
summary_path = Path(__file__).resolve().parents[2] / "docs" / "physical_design_summary.md"
if summary_path.is_file():
    st.header("Selected final design")
    st.markdown(summary_path.read_text())
else:
    st.info(f"`{summary_path}` not found — add it to describe the final selection.")
