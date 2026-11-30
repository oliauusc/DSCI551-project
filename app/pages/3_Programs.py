"""Programs — live MySQL: Q6-style program rankings and Q7-style best value."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import mysql_db, queries

st.set_page_config(page_title="Programs", page_icon="🎯", layout="wide")
st.title("Programs")
st.caption(
    "Live MySQL queries — Q6 (highest-earning programs at one institution) and "
    "Q7 (best earnings-to-debt fields). Programs whose one-year earnings or "
    "debt are suppressed or missing are excluded by these queries; blank cells "
    "elsewhere are suppressed values."
)

ui.require_mysql()

try:
    default_name = queries.institution_name(queries.DEFAULT_PARAMS["q6_programs_at_institution"]["unitid"])
    fields = queries.list_fields()
except Exception as exc:
    st.error(f"Could not read lookup data from MySQL: {exc}")
    ui.stop_page()

# ---- Q6: programs at a chosen institution -------------------------------------
st.header("Q6 — Highest-earning programs at an institution")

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
    q6 = mysql_db.run_query(q6_sql, q6_params)
except Exception as exc:
    st.error(f"Q6 failed: {exc}")
    ui.stop_page()

if q6.empty:
    st.info("This institution has no programs with reported one-year earnings.")
else:
    st.metric("Programs with reported 1-yr earnings", len(q6))
    st.dataframe(q6, use_container_width=True, hide_index=True)
    top15 = q6.tail(15).set_index("title")["median_earnings_1yr"]
    st.bar_chart(top15, height=420)
    st.caption("Credential labels come from the `credential_level` lookup; titles from `field`.")

# ---- Q7: best value for a chosen field ----------------------------------------
st.header("Q7 — Best earnings-to-debt ratio for a field (bachelor's programs)")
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
    q7 = mysql_db.run_query(q7_sql, q7_params)
except Exception as exc:
    st.error(f"Q7 failed: {exc}")
    ui.stop_page()

st.metric("Institutions in ranking", len(q7))
if q7.empty:
    st.info("No programs meet these thresholds — try lowering the minimum graduates.")
else:
    st.dataframe(q7, use_container_width=True, hide_index=True)
    st.bar_chart(q7.set_index("name")["earnings_debt_ratio"].tail(15), height=420)
    st.caption(f"Top 20 of field {field_map[chosen_field]} with ≥ {minimum_graduates} graduates.")
