"""Institution Explorer — live MySQL, Q3 equivalent with parameterized filters."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import mysql_db, queries

st.set_page_config(page_title="Institution Explorer", page_icon="🔍", layout="wide")
ui.apply_brand_styles()
st.title("Institution Explorer")
ui.accent_label("Q3 · SELECTIVITY & OUTCOMES", ui.PINK)
st.markdown("### Which selective institutions pay the most?")
st.caption(
    "Live MySQL query — the notebook's Q3 (selective, high-earning institutions) "
    "plus optional state and ownership filters. Every filter value is a bound "
    "query parameter."
)

ui.require_mysql()

try:
    states = queries.distinct_states()
    ownership = queries.ownership_labels()
    years = queries.distinct_academic_years()
except Exception as exc:
    st.error(f"Could not read filter options from MySQL: {exc}")
    ui.stop_page()

with st.sidebar:
    st.header("Filters")
    state_map = dict(zip(states["state_code"], states["name"]))
    selected_states = st.multiselect(
        "State",
        list(state_map),
        format_func=lambda code: f"{code} — {state_map.get(code, code)}",
    )
    ownership_map = dict(zip(ownership["label"], ownership["ownership_id"]))
    ownership_label = st.selectbox("Ownership", ["All", *ownership_map])
    year_options = [int(y) for y in years["academic_year"]]
    year = st.selectbox("Academic year", ["All", *year_options])
    max_admission = st.slider("Maximum admission rate", 0.0, 1.0, 1.0, 0.05)
    min_earnings = st.number_input(
        "Minimum 10-yr median earnings ($)", 0, 200000, 0, step=5000
    )
    row_limit = st.select_slider("Result limit", [50, 100, 200, 500, 1000], value=200)
    run_clicked = st.button("Run query", type="primary", width="stretch")

sql, params = queries.institution_explorer_query(
    states=selected_states or None,
    ownership_id=ownership_map.get(ownership_label),
    academic_year=year if year != "All" else None,
    max_admission_rate=max_admission if max_admission < 1.0 else None,
    min_earnings=float(min_earnings) if min_earnings else None,
    row_limit=row_limit,
)

if not run_clicked:
    st.info(
        "Filters are ready — press **Run query** in the sidebar to execute.",
        icon="▶️",
    )
    ui.show_sql("institution explorer (pending)", sql, params)
    ui.stop_page()

try:
    results, elapsed_ms = mysql_db.run_query_timed(sql, params)
except Exception as exc:
    st.error(f"Query failed: {exc}")
    ui.stop_page()

st.metric("Matching institution-years", f"{len(results):,}")
ui.duration_caption(elapsed_ms, len(results))
ui.show_sql("institution explorer", sql, params)

if results.empty:
    st.info("No rows match these filters — widen the admission-rate or earnings bounds.")
    ui.stop_page()

st.dataframe(results, width="stretch", hide_index=True)
st.caption("Rows are ordered by 10-yr median earnings (descending). Blank cells are suppressed values.")

st.subheader("Admission rate vs. 10-yr median earnings")
st.scatter_chart(
    results,
    x="admission_rate",
    y="median_earnings_10yr",
    color="ownership",
    height=420,
    alt="Scatterplot of admission rate versus ten-year median earnings by ownership",
)
