"""Programs — live MySQL: Q6 program rankings, Q7 best value, and Q5
bachelor's-field earnings vs debt."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import mysql_db, queries

st.set_page_config(page_title="Programs", page_icon="🎯", layout="wide")
ui.apply_brand_styles()
st.title("Programs")
st.caption(
    "Live MySQL queries — Q6 (highest-earning programs at one institution), "
    "Q7 (best earnings-to-debt fields), and Q5 (bachelor's-field earnings vs "
    "debt). Programs whose one-year earnings or debt are suppressed or missing "
    "are excluded by these queries; blank cells elsewhere are suppressed values."
)

ui.require_mysql()

try:
    default_name = queries.institution_name(queries.DEFAULT_PARAMS["q6_programs_at_institution"]["unitid"])
    fields = queries.list_fields()
except Exception as exc:
    st.error(f"Could not read lookup data from MySQL: {exc}")
    ui.stop_page()

# ---- Q6: programs at a chosen institution -------------------------------------
ui.accent_label("Q6 · PROGRAM OUTCOMES", ui.PINK)
st.markdown("### Which programs at this institution have the highest earnings?")

search_term = st.text_input("Search institutions by name", placeholder="e.g. Arizona State")
matches = None
if len(search_term.strip()) >= 2:
    try:
        matches = queries.search_institutions(search_term.strip(), limit=50)
    except Exception as exc:
        st.error(f"Institution search failed: {exc}")
        ui.stop_page()

if matches is not None and len(matches):
    options = {f"{row.name} ({row.state_code}) — {row.unitid}": int(row.unitid) for row in matches.itertuples()}
elif matches is not None:
    options = {}
    st.info("No institutions match that search.")
else:
    options = (
        {f"{default_name} — {queries.DEFAULT_PARAMS['q6_programs_at_institution']['unitid']} (notebook Q6 school)": 104151}
        if default_name
        else {}
    )

if not options:
    ui.stop_page()
chosen_label = st.selectbox("Institution", list(options))
chosen_unitid = options[chosen_label]

try:
    q6_sql, q6_params = queries.workload("q6_programs_at_institution", unitid=chosen_unitid)
    q6, q6_ms = mysql_db.run_query_timed(q6_sql, q6_params)
except Exception as exc:
    st.error(f"Q6 failed: {exc}")
    ui.stop_page()

if q6.empty:
    st.info("This institution has no programs with reported one-year earnings.")
else:
    st.metric("Programs with reported 1-yr earnings", len(q6))
    ui.duration_caption(q6_ms, len(q6))
    ui.show_sql("Q6", q6_sql, q6_params)
    st.dataframe(q6.head(15), width="stretch", hide_index=True)
    if len(q6) > 15:
        with st.expander(f"Full Q6 table ({len(q6)} rows)"):
            st.dataframe(q6, width="stretch", hide_index=True)
    # Results are already best-to-worst; show the top 15 in ascending order so
    # the best program appears at the top of the chart.
    top15 = (
        q6.head(15)
        .sort_values("median_earnings_1yr")
        .set_index("title")["median_earnings_1yr"]
    )
    st.bar_chart(
        top15,
        height=420,
        alt="Bar chart of the fifteen highest-earning programs at the selected institution",
    )
    st.caption("Top 15 by one-year median earnings. Credential labels come from `credential_level`; titles from `field`.")

# ---- Q7: best value for a chosen field ----------------------------------------
ui.accent_label("Q7 · BEST VALUE", ui.TEAL)
st.markdown("### Which fields give the best earnings-to-debt value?")
field_labels = [f"{row.title} ({row.cip4})" for row in fields.itertuples()]
field_map = {label: row.cip4 for label, row in zip(field_labels, fields.itertuples())}
default_cip4 = queries.DEFAULT_PARAMS["q7_best_value_for_field"]["cip4"]
default_field_index = next(
    (i for i, label in enumerate(field_labels) if field_map[label] == default_cip4), 0
)
chosen_field = st.selectbox("CIP field", field_labels, index=default_field_index)
minimum_graduates = st.slider("Minimum graduates", 0, 200, 20, step=5)

try:
    q7_sql, q7_params = queries.workload(
        "q7_best_value_for_field",
        cip4=field_map[chosen_field],
        minimum_graduates=minimum_graduates,
    )
    q7, q7_ms = mysql_db.run_query_timed(q7_sql, q7_params)
except Exception as exc:
    st.error(f"Q7 failed: {exc}")
    ui.stop_page()

st.metric("Institutions in ranking", len(q7))
ui.duration_caption(q7_ms, len(q7))
ui.show_sql("Q7", q7_sql, q7_params)
if q7.empty:
    st.info("No programs meet these thresholds — try lowering the minimum graduates.")
else:
    st.dataframe(q7.head(15), width="stretch", hide_index=True)
    if len(q7) > 15:
        with st.expander(f"Full Q7 table ({len(q7)} rows)"):
            st.dataframe(q7, width="stretch", hide_index=True)
    # Results are best-to-worst; chart the top 15 in ascending order so the
    # best ratio appears first.
    best_ratio = (
        q7.head(15)
        .sort_values("earnings_debt_ratio")
        .set_index("name")["earnings_debt_ratio"]
    )
    st.bar_chart(
        best_ratio,
        height=420,
        alt="Bar chart of the fifteen highest earnings-to-debt ratios for the selected field",
    )
    st.caption(f"Top 20 of field {field_map[chosen_field]} with ≥ {minimum_graduates} graduates.")

# ---- Q5: bachelor's fields, earnings vs debt ----------------------------------
ui.accent_label("Q5 · FIELDS BALANCED", ui.LAVENDER)
st.markdown("### Which bachelor's fields balance earnings and debt?")
st.caption("Live aggregation of programs by CIP field — the notebook's Q5 with adjustable thresholds.")

q5_top_n = st.segmented_control("Results to show", [10, 25, 50], default=25)
q5_min_programs = st.slider("Minimum reporting programs per field", 5, 100, 10, step=5)

try:
    q5_sql, q5_params = queries.q5_bachelors_fields_interactive(
        minimum_programs=q5_min_programs, top_n=q5_top_n
    )
    q5, q5_ms = mysql_db.run_query_timed(q5_sql, q5_params)
except Exception as exc:
    st.error(f"Q5 failed: {exc}")
    ui.stop_page()

st.metric("Fields meeting the threshold", len(q5))
ui.duration_caption(q5_ms, len(q5))
ui.show_sql("Q5 (interactive)", q5_sql, q5_params)
if q5.empty:
    st.info("No fields have this many reporting bachelor's programs — lower the minimum.")
else:
    st.scatter_chart(
        q5,
        x="avg_of_program_debt_medians",
        y="avg_of_program_earnings_medians",
        x_label="Avg of program debt medians ($)",
        y_label="Avg of program earnings medians ($)",
        height=420,
        alt="Scatterplot of average debt versus average earnings across bachelor's fields",
    )
    st.dataframe(q5.head(15), width="stretch", hide_index=True)
    if len(q5) > 15:
        with st.expander(f"Full Q5 table ({len(q5)} rows)"):
            st.dataframe(q5, width="stretch", hide_index=True)
    st.caption("Highest average one-year earnings first. Blank cells are suppressed values.")
