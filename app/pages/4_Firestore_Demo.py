"""Firestore Demo — live Firestore queries against the notebook's demo subset.

The `institutions_demo` collection contains ONLY the subset loaded by the
notebook: 10 institutions (including Q6 school UNITID 104151) and their 1,688
program documents. It is not the full College Scorecard dataset.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pandas as pd
import streamlit as st

from app import ui
from src import firebase_db, mysql_db, queries

st.set_page_config(page_title="Firestore Demo", page_icon="🔥", layout="wide")
ui.apply_brand_styles()
st.title("Firestore Demo")
st.caption(
    "Live Firestore queries against collection "
    f"`{firebase_db.INSTITUTIONS_COLLECTION}` — the notebook's denormalized "
    "demo subset, not the full College Scorecard dataset."
)

MISSING_INDEX_HINT = (
    "This query needs a Firestore index that does not exist yet. Open "
    "Firebase console → Firestore → Indexes and create the index from the "
    "link in the error below (single-field automatic indexing covers both "
    "demo queries, so this usually means custom indexing was disabled)."
)

try:
    institutions = firebase_db.list_institutions()
except firebase_db.FirebaseNotConfigured as exc:
    st.warning(
        f"{exc}\n\n"
        "The demo needs the Firebase project used by the notebook "
        f"(`{firebase_db.INSTITUTIONS_COLLECTION}` collection). Configure "
        "credentials and reload.",
        title="Firestore is not configured",
    )
    ui.stop_page()
except Exception as exc:
    st.warning(f"Firestore is unreachable: {exc}", title="Firestore is unreachable")
    ui.stop_page()

# ---- Subset disclosure ---------------------------------------------------------
st.info(
    f"This collection holds **{len(institutions)} institutions** — the "
    f"notebook's Q6 school (UNITID {firebase_db.DEMO_UNITID}) plus 5 "
    "state/ownership peers and 4 non-peers — with **all** of their program "
    "documents. The other ~6,260 institutions in the MySQL database are *not* "
    "in Firestore.",
    title="Demo subset only",
)

# ---- 1. Retrieve an institution document by UNITID ------------------------------
st.header("Document lookup by UNITID")
unitid_input = st.text_input("UNITID", str(firebase_db.DEMO_UNITID))
try:
    document = firebase_db.get_institution(unitid_input.strip())
except Exception as exc:
    document = None
    if firebase_db.is_missing_index_error(exc):
        st.warning(MISSING_INDEX_HINT)
    else:
        st.error(f"Lookup failed: {exc}")

if document:
    cols = st.columns(4)
    cols[0].metric("Name", document.get("name", "—") if document.get("name") else "—")
    cols[1].metric("State / ownership", f"{document.get('state_code', '—')} / {document.get('ownership_id', '—')}")
    cols[2].metric("City", document.get("city", "—") or "—")
    cols[3].metric(
        "10-yr median earnings",
        f"${document.get('median_earnings_10yr'):,.0f}" if document.get("median_earnings_10yr") else "—",
    )
    with st.expander("Raw document"):
        st.json(document, expanded=False)
elif unitid_input.strip():
    st.warning(f"No document with UNITID {unitid_input.strip()} — try one of the loaded UNITIDs below.")
    st.caption(", ".join(sorted(row["unitid"] for row in institutions)))

# ---- 2. Filter the loaded subset by state and ownership ------------------------
st.header("Peer filter — state_code + ownership_id")
loaded_states = sorted({row.get("state_code") for row in institutions if row.get("state_code")})
loaded_ownerships = sorted({int(row["ownership_id"]) for row in institutions if row.get("ownership_id") is not None})
ownership_names = {1: "Public", 2: "Private nonprofit", 3: "Private for-profit"}
state_choice = st.selectbox("state_code", loaded_states, index=loaded_states.index("AZ") if "AZ" in loaded_states else 0)
owner_choice = st.selectbox(
    "ownership_id",
    loaded_ownerships,
    format_func=lambda oid: f"{oid} — {ownership_names.get(oid, '?')}",
    index=loaded_ownerships.index(1) if 1 in loaded_ownerships else 0,
)

try:
    filtered = firebase_db.query_institutions(state_code=state_choice, ownership_id=owner_choice)
except Exception as exc:
    filtered = None
    if firebase_db.is_missing_index_error(exc):
        st.warning(MISSING_INDEX_HINT)
        st.code(str(exc))
    else:
        st.error(f"Filter query failed: {exc}")

if filtered is not None:
    st.metric("Documents matching equality filters", len(filtered))
    st.dataframe(
        [{"unitid": row["unitid"], "name": row.get("name"), "city": row.get("city"),
          "state_code": row.get("state_code"), "ownership_id": row.get("ownership_id")}
         for row in filtered],
        width="stretch",
        hide_index=True,
    )
    st.caption("Live compound equality query (FieldFilter == on both fields).")

# ---- 3. Rank programs by median_earnings_1yr -----------------------------------
st.header("Program ranking — median_earnings_1yr (descending)")
program_options = {
    f"{row.get('name', row['unitid'])} — {row['unitid']}": row["unitid"]
    for row in institutions
}
default_school = str(firebase_db.DEMO_UNITID)
default_program_index = next(
    (i for i, unitid in enumerate(program_options.values()) if unitid == default_school), 0
)
program_school_label = st.selectbox(
    "Institution",
    list(program_options),
    index=default_program_index,
)
program_school = program_options[program_school_label]  # the UNITID document ID
program_limit = st.segmented_control("Programs to show", [5, 10, 25], default=25)

try:
    programs = firebase_db.top_programs(program_school, limit=program_limit)
except Exception as exc:
    programs = []
    if firebase_db.is_missing_index_error(exc):
        st.warning(MISSING_INDEX_HINT)
        st.code(str(exc))
    else:
        st.error(f"Program query failed: {exc}")

if programs:
    st.metric("Programs with reported 1-yr earnings", len(programs))
    st.dataframe(
        [{
            "program doc ID": row.get("program_id"),
            "field title": row.get("title"),
            "credential": row.get("credential"),
            "cip4": row.get("cip4"),
            "cred_level": row.get("cred_level"),
            "graduates": row.get("graduates"),
            "median_debt": row.get("median_debt"),
            "median_earnings_1yr": row.get("median_earnings_1yr"),
        } for row in programs],
        width="stretch",
        hide_index=True,
    )
    # Results are already descending; chart the top 15 (best first).
    chartable = [
        row for row in programs
        if row.get("median_earnings_1yr") is not None
    ][:15]
    if chartable:
        st.bar_chart(
            {row.get("title", row["program_id"]): row["median_earnings_1yr"] for row in chartable},
            height=420,
            alt="Bar chart of program one-year median earnings for the selected institution",
        )
    st.caption(
        "`title` and `credential` are denormalized copies stored on each program "
        "document at load time — reading programs needs no lookup-table joins."
    )
elif program_school:
    st.info("No program documents found for this institution in the demo subset.")

# ---- 4. Live MySQL vs Firestore comparison --------------------------------------
st.header("MySQL vs Firestore — same UNITID, both live")
mysql_ok, mysql_detail = ui.mysql_status()
if not mysql_ok:
    st.info(
        f"{mysql_detail}\n\nThe comparison panel needs MySQL running with the "
        "loaded database; the Firestore sections above already work on their own.",
        title="Comparison needs MySQL",
    )
    ui.stop_page()

compare_limit = st.segmented_control("Rows to compare", [5, 10, 25], default=25)
run_comparison = st.button("Run comparison", type="primary", width="stretch")

if run_comparison:
    started = time.perf_counter()
    try:
        firestore_rows = firebase_db.top_programs(program_school, limit=compare_limit)
    except Exception as exc:
        firestore_rows = None
        st.error(f"Firestore query failed: {exc}")
    firestore_ms = (time.perf_counter() - started) * 1000

    mysql_rows = None
    mysql_ms = None
    if firestore_rows is not None:
        q6c_sql, q6c_params = queries.q6_programs_interactive(program_school, top_n=compare_limit)
        try:
            mysql_rows, mysql_ms = mysql_db.run_query_timed(q6c_sql, q6c_params)
        except Exception as exc:
            st.error(f"MySQL query failed: {exc}")

    if firestore_rows is not None and mysql_rows is not None:
        columns = ["institution", "cip4", "title", "credential", "graduates",
                   "median_debt", "median_earnings_1yr"]
        school_name = firebase_db.get_institution(program_school).get("name")
        firestore_frame = pd.DataFrame(
            [{**row, "institution": school_name} for row in firestore_rows],
            columns=columns,
        )

        metric_cols = st.columns(4)
        metric_cols[0].metric("Firestore rows", len(firestore_frame))
        metric_cols[1].metric("MySQL rows", len(mysql_rows))
        metric_cols[2].metric("Firestore time", f"{firestore_ms:.1f} ms")
        metric_cols[3].metric("MySQL time", f"{mysql_ms:.1f} ms")
        st.caption(
            "Timings are illustrative request latency, not a controlled "
            "database-performance benchmark: Firestore includes network "
            "round-trip latency to Google's servers, while MySQL runs on this "
            "machine. Use the notebook's physical-design experiments for "
            "controlled measurements."
        )

        firestore_earnings = [row.get("median_earnings_1yr") for row in firestore_rows]
        mysql_earnings = mysql_rows["median_earnings_1yr"].tolist()
        if firestore_earnings == mysql_earnings:
            st.success("Rankings match — identical earnings order in both stores.")
        elif sorted(firestore_earnings) == sorted(mysql_earnings):
            st.info("Same earnings values; tied programs may be ordered differently.")
        else:
            st.warning("Rankings differ — check for stale Firestore documents.")

        left, right = st.columns(2)
        left.markdown(
            '<span style="color:#42C7BD;font-weight:700;letter-spacing:0.06em;">FIRESTORE</span>'
            '<span style="color:#B8C4C7;"> · one subcollection read</span>',
            unsafe_allow_html=True,
        )
        left.dataframe(firestore_frame, width="stretch", hide_index=True)
        right.markdown(
            '<span style="color:#F06AA6;font-weight:700;letter-spacing:0.06em;">MYSQL Q6</span>'
            '<span style="color:#B8C4C7;"> · four-table join</span>',
            unsafe_allow_html=True,
        )
        right.dataframe(mysql_rows, width="stretch", hide_index=True)
        ui.show_sql("MySQL Q6 (comparison)", q6c_sql, q6c_params)

        st.markdown(
            "**What this comparison shows**\n"
            "- MySQL answers by **joining four normalized tables** "
            "(`program` → `institution` → `field` → `credential_level`) on every read.\n"
            "- Firestore reads **one subcollection** — the school's programs — with "
            "`title` and `credential` already copied onto each document.\n"
            "- Firestore avoids joins but **duplicates labels**: if a field title or "
            "credential label changes, every affected program document must be updated.\n"
            "- MySQL holds all ~6,300 institutions and supports arbitrary joins and "
            "aggregates; Firestore is fast for single-profile and ranked reads over "
            "the loaded subset only."
        )
else:
    st.caption("Press **Run comparison** to execute both live queries and compare them side by side.")

st.divider()
st.caption(
    "MySQL vs Firestore: MySQL answers arbitrary relational filters and joins "
    "over all ~6,300 institutions; Firestore gives fast single-document "
    "profile reads and simple ranked list reads for the loaded subset, at the "
    "cost of duplicated labels and no cross-collection joins."
)
