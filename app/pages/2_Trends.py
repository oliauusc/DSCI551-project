"""Trends — live MySQL: Q1 public earnings by state, Q2 net price & debt,
Q4 tuition trend by ownership."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import mysql_db, queries

st.set_page_config(page_title="Trends", page_icon="📈", layout="wide")
st.title("Trends")
st.caption(
    "Live MySQL queries — the notebook's Q1, Q2, and Q4 workload, executed with "
    "bound parameters on every page load."
)

ui.require_mysql()

try:
    years = [int(y) for y in queries.distinct_academic_years()["academic_year"]]
except Exception as exc:
    st.error(f"Could not read years from MySQL: {exc}")
    ui.stop_page()
default_year = 2022 if 2022 in years else (years[0] if years else None)

# ---- Q1: public earnings by state -------------------------------------------
st.header("Q1 — Public institutions: average 10-yr earnings by state")
st.caption("States with at least 10 reporting public institutions; top 15.")
try:
    q1_sql, q1_params = queries.workload("q1_public_earnings_by_state")
    q1 = mysql_db.run_query(q1_sql, q1_params)
except Exception as exc:
    st.error(f"Q1 failed: {exc}")
    ui.stop_page()

chart_q1 = q1.sort_values("avg_of_institution_medians", ascending=False).set_index("state_code")
st.bar_chart(chart_q1["avg_of_institution_medians"], height=380)
with st.expander("Q1 table"):
    st.dataframe(q1, use_container_width=True, hide_index=True)

# ---- Q2: net price & debt by state and ownership ------------------------------
st.header("Q2 — Net price and graduate debt by state × ownership")
selected_year = st.selectbox("Academic year (Q2 net price)", years, index=years.index(default_year))
try:
    q2_sql, q2_params = queries.workload("q2_cost_and_debt_by_state_ownership", year=selected_year)
    q2 = mysql_db.run_query(q2_sql, q2_params)
except Exception as exc:
    st.error(f"Q2 failed: {exc}")
    ui.stop_page()

q2_top = q2.sort_values("avg_net_price", ascending=False).head(20)
q2_top = q2_top.assign(group=q2_top["state_code"] + " · " + q2_top["ownership"])
st.bar_chart(q2_top.set_index("group")[["avg_net_price", "avg_of_institution_debt_medians"]], height=380)
st.caption(
    f"Top 20 of {len(q2)} state-ownership groups by average net price "
    f"(academic year {selected_year}; groups with at least 5 institutions)."
)
with st.expander("Q2 table (all groups)"):
    st.dataframe(q2, use_container_width=True, hide_index=True)

# ---- Q4: tuition trend by ownership -------------------------------------------
st.header("Q4 — Average in-state tuition over time, by ownership")
try:
    q4_sql, q4_params = queries.workload("q4_tuition_trend_by_ownership")
    q4 = mysql_db.run_query(q4_sql, q4_params)
except Exception as exc:
    st.error(f"Q4 failed: {exc}")
    ui.stop_page()

st.line_chart(
    q4,
    x="academic_year",
    y="avg_in_state_tuition",
    color="ownership",
    height=380,
)
st.caption("Selected academic years: 2005, 2010, 2015, 2019, 2022.")
with st.expander("Q4 table"):
    st.dataframe(q4, use_container_width=True, hide_index=True)
