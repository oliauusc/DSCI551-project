"""Cached Firebase client and Firestore query helpers for the demo subset.

The live demo data lives in the `institutions_demo` collection (one document
per institution, document ID = UNITID string) with a `programs` subcollection
per institution (document ID = "{cip4}_{cred_level}"). Program documents carry
denormalized `title` and `credential` values copied at load time.

This collection contains ONLY the demo subset loaded by the Firestore notebook
(10 institutions, 1,688 programs) — not the full College Scorecard dataset.
"""
from __future__ import annotations

import pandas as pd

from src import config

INSTITUTIONS_COLLECTION = "institutions_demo"
PROGRAMS_SUBCOLLECTION = "programs"
DEMO_EXPECTED_INSTITUTIONS = 10
DEMO_EXPECTED_PROGRAMS = 1688
DEMO_UNITID = 104151  # Arizona State University Campus Immersion (Q6 school)

APP_NAME = "dsci551-streamlit"

_CLIENT = None


class FirebaseNotConfigured(RuntimeError):
    """Raised when no Firebase credentials can be resolved."""


def reset_client() -> None:
    global _CLIENT
    _CLIENT = None


# ---- Pure document transforms (no Firebase connection required) ----


def program_document_id(cip4: str, cred_level: int) -> str:
    return f"{str(cip4).zfill(4)}_{int(cred_level)}"


def _native(value):
    """Convert pandas/numpy scalars to JSON-native values; NaN -> None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        return value.item()
    return value


def institution_document(record: dict) -> dict:
    """Firestore-ready institution body (unitid becomes the document ID)."""
    body = {key: _native(value) for key, value in record.items() if key != "unitid"}
    body.pop("program_id", None)
    return body


def program_document(record: dict) -> dict:
    """Firestore-ready program body with denormalized title/credential kept."""
    body = {key: _native(value) for key, value in record.items() if key != "unitid"}
    body["cip4"] = str(body.get("cip4") or "").zfill(4)
    body["cred_level"] = int(body["cred_level"])
    return body


def is_missing_index_error(exc: Exception) -> bool:
    """Detect Firestore's FAILED_PRECONDITION missing-index error text."""
    text = str(exc)
    return "requires an index" in text or "create it here" in text


# ---- Client management ----


def get_client():
    """Return a cached Firestore client, initializing the named app once."""
    global _CLIENT
    if _CLIENT is not None:
        return _CLIENT

    import firebase_admin
    from firebase_admin import credentials, firestore

    mode, payload = config.firebase_credentials()
    try:
        app = firebase_admin.get_app(APP_NAME)
    except ValueError:
        if mode is None:
            raise FirebaseNotConfigured(
                "Firebase is not configured. Add the [firebase.service_account] "
                "section to .streamlit/secrets.toml (see "
                ".streamlit/secrets.example.toml), or set "
                "GOOGLE_APPLICATION_CREDENTIALS to a service-account JSON file."
            )
        if mode == "dict":
            app = firebase_admin.initialize_app(
                credentials.Certificate(payload), name=APP_NAME
            )
        elif mode == "file":
            if not payload.is_file():
                raise FirebaseNotConfigured(
                    f"Firebase service-account file not found: {payload}"
                )
            app = firebase_admin.initialize_app(
                credentials.Certificate(str(payload)), name=APP_NAME
            )
        else:  # "adc"
            app = firebase_admin.initialize_app(
                options=config.firebase_project_id() and {"projectId": config.firebase_project_id()},
                name=APP_NAME,
            )
    expected = config.firebase_project_id()
    if expected and app.project_id != expected:
        raise FirebaseNotConfigured(
            f"Firebase credentials point to project {app.project_id!r}, "
            f"but FIREBASE_PROJECT_ID is set to {expected!r}."
        )
    _CLIENT = firestore.client(app=app)
    return _CLIENT


def _institution_ref(client=None):
    client = client or get_client()
    return client.collection(INSTITUTIONS_COLLECTION)


# ---- Live Firestore queries used by the demo page ----


def list_institutions(client=None) -> list[dict]:
    """All institution documents in the demo subset (small collection)."""
    docs = _institution_ref(client).stream()
    return [{**doc.to_dict(), "unitid": doc.id} for doc in docs]


def get_institution(unitid: str, client=None) -> dict | None:
    """Fetch one institution document by its UNITID (document ID)."""
    snapshot = _institution_ref(client).document(str(unitid)).get()
    if not snapshot.exists:
        return None
    return {**snapshot.to_dict(), "unitid": snapshot.id}


def query_institutions(state_code: str | None = None, ownership_id: int | None = None, client=None) -> list[dict]:
    """Equality filters over the loaded subset, mirroring the notebook query."""
    from google.cloud.firestore_v1.base_query import FieldFilter

    query = _institution_ref(client)
    if state_code:
        query = query.where(filter=FieldFilter("state_code", "==", state_code))
    if ownership_id is not None:
        query = query.where(filter=FieldFilter("ownership_id", "==", int(ownership_id)))
    rows = [{**doc.to_dict(), "unitid": doc.id} for doc in query.stream()]
    rows.sort(key=lambda row: int(row["unitid"]))
    return rows


def top_programs(unitid: str, limit: int = 25, client=None) -> list[dict]:
    """Programs ranked by median_earnings_1yr DESC, exactly like notebook Q6."""
    from google.cloud.firestore_v1.base_query import FieldFilter
    from firebase_admin import firestore

    query = (
        _institution_ref(client)
        .document(str(unitid))
        .collection(PROGRAMS_SUBCOLLECTION)
        .where(filter=FieldFilter("median_earnings_1yr", "!=", None))
        .order_by("median_earnings_1yr", direction=firestore.Query.DESCENDING)
        .limit(int(limit))
    )
    return [{**doc.to_dict(), "program_id": doc.id} for doc in query.stream()]
