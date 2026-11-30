"""Firestore Demo — live Firestore queries against the notebook's demo subset.

The `institutions_demo` collection contains ONLY the subset loaded by the
Firestore notebook: 10 institutions (including Q6 school UNITID 104151) and
their 1,688 program documents. It is not the full College Scorecard dataset.
"""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from app import ui
from src import firebase_db

st.set_page_config(page_title="Firestore Demo", page_icon="🔥", layout="wide")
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
        "**Firestore is not configured.**\n\n"
        f"{exc}\n\n"
        "The demo needs the Firebase project used by the Firestore notebook "
        "(`institutions_demo` collection). Configure credentials and reload."
    )
    ui.stop_page()
except Exception as exc:
    st.warning(f"**Firestore is unreachable.** {exc}")
    ui.stop_page()

# ---- Subset disclosure ---------------------------------------------------------
st.info(
    f"**Demo subset only.** This collection holds **{len(institutions)} "
    "institutions** — the notebook's Q6 school (UNITID "
    f"{firebase_db.DEMO_UNITID}) plus 5 state/ownership peers and 4 "
    "non-peers — with **all** of their program documents. The other ~6,260 "
    "institutions in the MySQL database are *not* in Firestore."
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
        use_container_width=True,
        hide_index=True,
    )
    st.caption("Live compound equality query (FieldFilter == on both fields).")

# ---- 3. Rank programs by median_earnings_1yr -----------------------------------
st.header("Program ranking — median_earnings_1yr (descending)")
name_by_unitid = {row["unitid"]: f"{row.get('name', row['unitid'])}" for row in institutions}
program_school = st.selectbox("Institution", list(name_by_unitid), index=list(name_by_unitid).index(str(firebase_db.DEMO_UNITID)) if str(firebase_db.DEMO_UNITID) in name_by_unitid else 0)

try:
    programs = firebase_db.top_programs(program_school, limit=25)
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
        use_container_width=True,
        hide_index=True,
    )
    chartable = [row for row in programs if row.get("median_earnings_1yr") is not None][-15:]
    if chartable:
        st.bar_chart(
            {row.get("title", row["program_id"]): row["median_earnings_1yr"] for row in chartable},
            height=420,
        )
    st.caption(
        "`title` and `credential` are denormalized copies stored on each program "
        "document at load time — reading programs needs no lookup-table joins."
    )
elif program_school:
    st.info("No program documents found for this institution in the demo subset.")

st.divider()
st.caption(
    "MySQL vs Firestore: MySQL answers arbitrary relational filters and joins "
    "over all ~6,300 institutions; Firestore gives fast single-document "
    "profile reads and simple ranked list reads for the loaded subset, at the "
    "cost of duplicated labels and no cross-collection joins."
)
