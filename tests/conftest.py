"""Make src/ importable and provide a deterministic SQLite-backed MySQL stand-in."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine, text

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    """No credentials leak into tests: config always looks unconfigured."""
    for name in (
        "MYSQL_HOST", "MYSQL_PORT", "MYSQL_USER", "MYSQL_PASSWORD",
        "MYSQL_DATABASE", "FIREBASE_SERVICE_ACCOUNT",
        "GOOGLE_APPLICATION_CREDENTIALS", "FIREBASE_PROJECT_ID",
        "ARTIFACTS_ROOT",
    ):
        monkeypatch.delenv(name, raising=False)
    from src import config

    monkeypatch.setattr(config, "_inline_service_account", lambda: None)
    # Ignore any local .streamlit/secrets.toml so tests always see the
    # "unconfigured" path regardless of the developer's machine.
    monkeypatch.setattr(config, "_secret", lambda *args, **kwargs: None)
    yield


DDL = """
CREATE TABLE state (state_code TEXT PRIMARY KEY, name TEXT);
CREATE TABLE ownership (ownership_id INTEGER PRIMARY KEY, label TEXT);
CREATE TABLE institution (
    unitid INTEGER PRIMARY KEY, opeid TEXT, name TEXT, city TEXT,
    state_code TEXT, zip TEXT, latitude REAL, longitude REAL,
    ownership_id INTEGER, locale INTEGER,
    median_earnings_10yr REAL, median_earnings_6yr REAL, grad_debt_median REAL
);
CREATE TABLE institution_year (
    unitid INTEGER, academic_year INTEGER, enrollment INTEGER,
    admission_rate REAL, tuition_in_state REAL, tuition_out_state REAL,
    net_price REAL, completion_rate_4yr REAL, retention_rate REAL,
    PRIMARY KEY (unitid, academic_year)
);
CREATE TABLE field (cip4 TEXT PRIMARY KEY, title TEXT);
CREATE TABLE credential_level (cred_level INTEGER PRIMARY KEY, label TEXT);
CREATE TABLE program (
    program_id INTEGER PRIMARY KEY, unitid INTEGER, cip4 TEXT, cred_level INTEGER,
    graduates INTEGER, median_debt REAL, earnings_count_1yr INTEGER,
    median_earnings_1yr REAL, median_earnings_4yr REAL, median_earnings_5yr REAL
);
"""


def _fixture_rows():
    """Small dataset exercising every workload query's thresholds."""
    institutions = []
    years = []
    # 11 public CA institutions, earnings 51000..61000, admission 0.10..0.20
    for i in range(11):
        institutions.append(
            (1000 + i, f"000{i:05d}", f"CA Public {i}", f"City {i}", "CA",
             "90000", 34.0 + i, -118.0 - i, 1, 12, 51000 + i * 1000.0, 40000.0, 20000.0)
        )
        years.append((1000 + i, 2022, 5000 + i, 0.10 + i * 0.01, 10000 + i, 20000 + i,
                      15000 + i, 0.6, 0.8))
    for i in range(5):  # 2005 rows (tuition trend)
        years.append((1000 + i, 2005, 4000 + i, None, 5000 + i, 9000 + i,
                      None, None, None))
    institutions.append(
        (2000, "00111000", "CA Private", "Pasadena", "CA", "91100",
         34.2, -118.1, 2, 12, 90000.0, 70000.0, 30000.0)
    )
    years.append((2000, 2022, 2000, 0.50, 40000, 55000, 30000, 0.85, 0.9))
    for i, unitid in enumerate((3000, 3001)):  # NY public pair (below HAVING >= 10)
        institutions.append(
            (unitid, f"00222{i}00", f"NY Public {i}", "New York", "NY", "10000",
             40.7, -74.0, 1, 11, 62000 + i * 1000.0, 50000.0, 15000.0)
        )
        years.append((unitid, 2022, 8000, 0.20, 9000 + i, 18000, 10000 + i, 0.7, 0.75))

    fields = [("1409", "Computer Engineering."),
              ("5202", "Business Administration, General."),
              ("1107", "Computer Science.")]
    credentials = [(3, "Bachelor's Degree"), (5, "Master's Degree")]

    programs = []
    program_id = 1
    # Q5 group: 11 bachelor's programs in CIP 1409 with earnings + debt
    for i in range(11):
        programs.append((program_id, 1000 + i, "1409", 3, 50 + i,
                         20000 + i * 100.0, 90 + i, 90000 + i * 1000.0,
                         100000.0, 110000.0))
        program_id += 1
    # Q6: 30 programs at unitid 1000 with earnings (credential level 5 so they
    # stay out of the cred-3 Q5/Q7 groups), plus one with NULL earnings.
    for j in range(30):
        programs.append((program_id, 1000, ["1107", "1409", "5202"][j % 3], 5,
                         5 + (j % 5), 10000 + j * 10.0, 10 + j, 1000 + j * 100.0,
                         None, None))
        program_id += 1
    programs.append((program_id, 1000, "1107", 3, 10, 9000.0, 5, None, None, None))
    program_id += 1
    # Q7: bachelor's business programs (5202) with debt and enough graduates
    programs.append((program_id, 1005, "5202", 3, 100, 20000.0, 80, 80000.0, None, None))
    program_id += 1
    programs.append((program_id, 2000, "5202", 3, 50, 35000.0, 40, 70000.0, None, None))
    program_id += 1
    # Q5 must exclude this one (debt NULL), Q7 too
    programs.append((program_id, 1006, "5202", 3, 30, None, 20, 80000.0, None, None))

    return institutions, years, fields, credentials, programs


@pytest.fixture
def sqlite_mysql(monkeypatch):
    """Route src.mysql_db/run_query at an in-memory SQLite engine with fixture data."""
    import src.mysql_db as mysql_db

    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        for statement in DDL.split(";"):
            if statement.strip():
                conn.execute(text(statement))
        institutions, years, fields, credentials, programs = _fixture_rows()

        def insert(table, columns, rows):
            if not rows:
                return
            placeholders = ", ".join(f":{c}" for c in columns)
            payload = [dict(zip(columns, row)) for row in rows]
            conn.execute(
                text(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"),
                payload,
            )

        insert("state", ["state_code", "name"], [("CA", "California"), ("NY", "New York"), ("AZ", "Arizona")])
        insert("ownership", ["ownership_id", "label"],
               [(1, "Public"), (2, "Private nonprofit"), (3, "Private for-profit")])
        insert("institution",
               ["unitid", "opeid", "name", "city", "state_code", "zip", "latitude",
                "longitude", "ownership_id", "locale", "median_earnings_10yr",
                "median_earnings_6yr", "grad_debt_median"], institutions)
        insert("institution_year",
               ["unitid", "academic_year", "enrollment", "admission_rate",
                "tuition_in_state", "tuition_out_state", "net_price",
                "completion_rate_4yr", "retention_rate"], years)
        insert("field", ["cip4", "title"], fields)
        insert("credential_level", ["cred_level", "label"], credentials)
        insert("program",
               ["program_id", "unitid", "cip4", "cred_level", "graduates",
                "median_debt", "earnings_count_1yr", "median_earnings_1yr",
                "median_earnings_4yr", "median_earnings_5yr"], programs)

    monkeypatch.setattr(mysql_db, "_ENGINE", engine)
    yield engine
    mysql_db.reset_engine()


@pytest.fixture
def sample_institution_record():
    return {
        "unitid": np.int64(104151),
        "opeid": "00108100",
        "name": "Arizona State University Campus Immersion",
        "state_code": "AZ",
        "ownership_id": pd.array([1], dtype="Int64")[0],
        "median_earnings_10yr": np.float64(62668.0),
        "grad_debt_median": float("nan"),
    }
