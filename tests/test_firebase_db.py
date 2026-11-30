"""Firestore document transforms and error classification (no live Firebase)."""
import numpy as np
import pandas as pd
import pytest

from src import firebase_db


def test_program_document_id_format():
    assert firebase_db.program_document_id("5202", 3) == "5202_3"
    assert firebase_db.program_document_id(5, 1) == "0005_1"
    assert firebase_db.program_document_id("1107", 6) == "1107_6"


def test_institution_document_drops_unitid_and_nulls():
    doc = firebase_db.institution_document({
        "unitid": np.int64(104151),
        "name": "Arizona State University Campus Immersion",
        "state_code": "AZ",
        "ownership_id": np.int64(1),
        "median_earnings_10yr": np.float64(62668.0),
        "grad_debt_median": float("nan"),
    })
    assert "unitid" not in doc
    assert doc["name"] == "Arizona State University Campus Immersion"
    assert doc["ownership_id"] == 1  # numpy scalar -> python int
    assert isinstance(doc["ownership_id"], int)
    assert doc["median_earnings_10yr"] == 62668.0
    assert doc["grad_debt_median"] is None  # NaN -> Firestore null


def test_program_document_keeps_denormalized_labels():
    doc = firebase_db.program_document({
        "unitid": np.int64(104151),
        "cip4": "5202",
        "cred_level": pd.array([3], dtype="Int64")[0],
        "graduates": np.float64(136.0),
        "median_debt": float("nan"),
        "title": "Business Administration, General.",
        "credential": "Bachelor's Degree",
    })
    assert doc["cip4"] == "5202"
    assert doc["cred_level"] == 3 and isinstance(doc["cred_level"], int)
    assert doc["graduates"] == 136
    assert doc["median_debt"] is None
    assert doc["title"] == "Business Administration, General."
    assert doc["credential"] == "Bachelor's Degree"
    assert "unitid" not in doc


def test_missing_index_error_detection():
    class Fake(Exception):
        pass

    assert firebase_db.is_missing_index_error(
        Fake("The query requires an index. You can create it here: https://..."))
    assert not firebase_db.is_missing_index_error(Fake("permission denied"))


def test_unconfigured_client_raises_friendly_error():
    with pytest.raises(firebase_db.FirebaseNotConfigured, match="secrets.toml"):
        firebase_db.get_client()


def test_constants_match_notebook_run():
    assert firebase_db.INSTITUTIONS_COLLECTION == "institutions_demo"
    assert firebase_db.PROGRAMS_SUBCOLLECTION == "programs"
    assert firebase_db.DEMO_EXPECTED_INSTITUTIONS == 10
    assert firebase_db.DEMO_EXPECTED_PROGRAMS == 1688
    assert firebase_db.DEMO_UNITID == 104151
