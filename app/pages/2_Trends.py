"""Trends — live MySQL: Q1 public earnings by state, Q2 net price & debt,
Q4 tuition trend by ownership."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import mysql_db, queries

st.set_page_config(page_title="Trends", page_icon="📈", layout="wide")
ui.apply_brand_styles()
st.title("Trends")
st.caption(
    "Live MySQL queries — the notebook's Q1, Q2, and Q4 workload, executed with "
    "bound parameters on every page load. Each section shows its SQL, bound "
    "parameters, and execution time."
)

ui.require_mysql()

try:
    years = [int(y) for y in queries.distinct_academic_years()["academic_year"]]
except Exception as exc:
    st.error(f"Could not read years from MySQL: {exc}")
    ui.stop_page()
default_year = 2022 if 2022 in years else (years[0] if years else None)

# ---- Q1: public earnings by state -------------------------------------------
ui.accent_label("Q1 · PUBLIC EARNINGS BY STATE", ui.PINK)
st.markdown("### Where do public-college graduates earn the most?")
st.caption("States with at least 10 reporting public institutions; top 15.")
try:
    q1_sql, q1_params = queries.workload("q1_public_earnings_by_state")
    q1, q1_ms = mysql_db.run_query_timed(q1_sql, q1_params)
except Exception as exc:
    st.error(f"Q1 failed: {exc}")
    ui.stop_page()

ui.duration_caption(q1_ms, len(q1))
chart_q1 = q1.sort_values("avg_of_institution_medians", ascending=False).set_index("state_code")
st.bar_chart(
    chart_q1["avg_of_institution_medians"],
    height=380,
    alt="Bar chart of average ten-year earnings medians by state",
)
with st.expander("Q1 table"):
    st.dataframe(q1, width="stretch", hide_index=True)
ui.show_sql("Q1", q1_sql, q1_params)

# ---- Q2: net price & debt by state and ownership ------------------------------
ui.accent_label("Q2 · COST & DEBT", ui.PINK)
st.markdown("### What does college cost by state and ownership?")
selected_year = st.selectbox("Academic year (Q2 net price)", years, index=years.index(default_year))
try:
    q2_sql, q2_params = queries.workload("q2_cost_and_debt_by_state_ownership", year=selected_year)
    q2, q2_ms = mysql_db.run_query_timed(q2_sql, q2_params)
except Exception as exc:
    st.error(f"Q2 failed: {exc}")
    ui.stop_page()

ui.duration_caption(q2_ms, len(q2))
q2_top = q2.sort_values("avg_net_price", ascending=False).head(20)
q2_top = q2_top.assign(group=q2_top["state_code"] + " · " + q2_top["ownership"])
st.bar_chart(
    q2_top.set_index("group")[["avg_net_price", "avg_of_institution_debt_medians"]],
    height=380,
    alt="Bar chart of average net price and graduate debt for top state-ownership groups",
)
st.caption(
    f"Top 20 of {len(q2)} state-ownership groups by average net price "
    f"(academic year {selected_year}; groups with at least 5 institutions)."
)
with st.expander("Q2 table (all groups)"):
    st.dataframe(q2, width="stretch", hide_index=True)
ui.show_sql("Q2", q2_sql, q2_params)

# ---- Q4: tuition trend by ownership -------------------------------------------
ui.accent_label("Q4 · TUITION OVER TIME", ui.PINK)
st.markdown("### How has in-state tuition changed over time?")
try:
    q4_sql, q4_params = queries.workload("q4_tuition_trend_by_ownership")
    q4, q4_ms = mysql_db.run_query_timed(q4_sql, q4_params)
except Exception as exc:
    st.error(f"Q4 failed: {exc}")
    ui.stop_page()

ui.duration_caption(q4_ms, len(q4))
st.line_chart(
    q4,
    x="academic_year",
    y="avg_in_state_tuition",
    color="ownership",
    height=380,
    alt="Line chart of average in-state tuition over time by ownership",
)
st.caption("Selected academic years: 2005, 2010, 2015, 2019, 2022.")
with st.expander("Q4 table"):
    st.dataframe(q4, width="stretch", hide_index=True)
ui.show_sql("Q4", q4_sql, q4_params)
