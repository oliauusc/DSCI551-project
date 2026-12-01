"""Overview page — the Streamlit entry point.

Hero, connection cards, headline metrics, pipeline, seven-table schema, and
the ER diagram. MySQL is the primary complete database; Firestore holds only
a demo subset.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import artifacts, firebase_db, queries

st.set_page_config(page_title="College Scorecard — Overview", page_icon="🎓", layout="wide")
ui.apply_brand_styles()

st.title("College Scorecard Database")
st.markdown(
    "Explore college costs, admissions, debt, and earnings through a "
    "normalized MySQL database and a focused Firestore comparison."
)
st.caption(
    "DSCI 551 final project — Olivia Liau & Selena Wang · U.S. Department of "
    "Education [College Scorecard](https://collegescorecard.ed.gov/data) bulk "
    "CSVs (official downloads, no live API calls)."
)

# ---- Connection cards -----------------------------------------------------------
mysql_ok, mysql_detail = ui.mysql_status()
firebase_ok, firebase_detail = ui.firebase_status()

mysql_card, fb_card = st.columns(2)
with mysql_card:
    st.metric(
        "MySQL · primary database",
        "✅ Connected" if mysql_ok else "⚠️ Unavailable",
    )
    st.caption(mysql_detail)
    st.markdown(
        '<span style="color:#F06AA6;font-size:0.78rem;font-weight:700;'
        'letter-spacing:0.08em;">COMPLETE SEVEN-TABLE DATASET · ALL EXPLORATORY QUERIES</span>',
        unsafe_allow_html=True,
    )
with fb_card:
    st.metric(
        "Firestore · demo subset",
        "✅ Connected" if firebase_ok else "⚠️ Unavailable",
    )
    st.caption(firebase_detail)
    st.markdown(
        '<span style="color:#42C7BD;font-size:0.78rem;font-weight:700;'
        'letter-spacing:0.08em;">10 INSTITUTIONS · 1,688 PROGRAMS · DOCUMENT MODEL DEMO</span>',
        unsafe_allow_html=True,
    )
st.caption(
    "MySQL holds the full seven-table dataset and answers every exploratory "
    "query. Firestore holds only the demonstration subset used to compare "
    "document-model reads with relational ones — it is not the full dataset."
)

# ---- Headline metrics -----------------------------------------------------------
st.header("At a glance")
counts = None
if mysql_ok:
    try:
        counts = queries.database_row_counts()
    except Exception as exc:
        st.warning(f"Could not read live row counts: {exc}")

total_rows = int(counts["row_count"].sum()) if counts is not None else None
metric_cols = st.columns(3)
metric_cols[0].metric(
    "Total rows",
    f"{total_rows:,}" if total_rows is not None else "—",
    help="Exact live COUNT(*) across all seven tables.",
)
metric_cols[1].metric("Relational tables", "7")
metric_cols[2].metric("Database models", "2", help="Relational (MySQL) and document (Firestore).")

if counts is not None:
    with st.expander("Exact row counts (live COUNT(*))"):
        st.dataframe(counts, width="stretch", hide_index=True)
else:
    st.warning(
        f"{mysql_detail}\n\n{ui.MYSQL_SETUP_HINT}",
        title="MySQL is unavailable, so live counts are hidden",
    )

# ---- Pipeline -------------------------------------------------------------------
st.header("Pipeline")
st.markdown(
    """
```
Official bulk ZIPs (Google Drive, never committed)
   │  final notebook: checksums, cleaning, suppressed values → NULL
   ▼
Cleaned CSVs ──► MySQL 8 (7 tables)  ◄── live queries: Explorer · Trends · Programs
   │                  │
   │                  └──► Firestore "institutions_demo" (10 institutions)
   │                          ◄── live queries: Firestore Demo · comparison panel
   └──► notebook evidence ──► artifacts/ (figures, tables, plans, metadata)
                              ◄── Physical Design page (precomputed, labeled)
```
"""
)

# ---- Schema summary ---------------------------------------------------------------
st.header("Schema summary")
st.markdown(
    """
| Table | Grain | Keys | Main measures |
|---|---|---|---|
| `state` | one row per state, territory, or represented jurisdiction — **59 geographic jurisdictions** | `state_code` PK | name |
| `ownership` | lookup, 3 rows | `ownership_id` PK | label |
| `institution` | one row per institution (most-recent cohort) | `unitid` PK, FKs to state/ownership | 10-yr & 6-yr median earnings, graduate debt |
| `institution_year` | one row per institution × academic year (2005/10/15/19/22) | (`unitid`, `academic_year`) PK, FK to institution | enrollment, admission rate, tuition, net price, completion, retention |
| `field` | lookup of 4-digit CIP fields | `cip4` PK | title |
| `credential_level` | lookup, 9 rows | `cred_level` PK | label |
| `program` | pooled field-of-study records | `program_id` PK, natural key (`unitid`, `cip4`, `cred_level`), FKs | graduates, median debt, 1/4/5-yr median earnings |

Privacy-suppressed source values (`PS`, `PrivacySuppressed`, `NA`, …) were
converted to SQL `NULL` by the notebook before loading — they appear as blank
cells throughout the app.
"""
)

# ---- ER diagram ---------------------------------------------------------------------
st.header("Entity-relationship diagram")
er_path = artifacts.find_figure(artifacts.ER_FIGURE)
if er_path is not None:
    st.image(
        er_path,
        caption="Generated by the final notebook (graphviz).",
        alt="Entity-relationship diagram of the seven College Scorecard tables",
    )
else:
    st.info(
        f"ER diagram not found. Expected it at `{artifacts.artifact_dir('figures') or 'artifacts/figures'}/{artifacts.ER_FIGURE}`. "
        "Run the final notebook to regenerate it."
    )

st.caption(
    "The notebooks in `notebook/` reproduce everything this app shows — "
    "cleaning, loading, all seven workload queries, physical-design "
    "experiments, and the Firestore subset. Exported evidence in `artifacts/` "
    "is used only on the Physical Design page as precomputed experiment data."
)
