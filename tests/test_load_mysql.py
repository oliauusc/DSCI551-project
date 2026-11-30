"""Idempotent loading logic (pure planning + CSV dtype handling)."""
import pandas as pd
import pytest

from src.load_mysql import (
    LOAD_ORDER,
    _split_sql_script,
    mysql_ready,
    plan_load,
    read_clean_table,
)


def test_split_sql_script_ignores_semicolons_inside_comments():
    script = """
-- header comment; with a semicolon inside
CREATE TABLE a (id INT); -- trailing; comment text
CREATE INDEX idx_a ON a (id);
"""
    statements = _split_sql_script(script)
    assert statements == ["CREATE TABLE a (id INT)", "CREATE INDEX idx_a ON a (id)"]


def test_plan_load_skips_populated_tables():
    counts = {table: 100 for table in LOAD_ORDER}
    plan = plan_load(counts, rebuild=False)
    assert set(plan.values()) == {"skip"}
    assert list(plan) == LOAD_ORDER


def test_plan_load_loads_empty_tables():
    counts = {**{table: 0 for table in LOAD_ORDER}, "state": 59, "ownership": 3}
    plan = plan_load(counts, rebuild=False)
    assert plan["state"] == "skip"
    assert plan["ownership"] == "skip"
    assert all(plan[table] == "load" for table in LOAD_ORDER if table not in ("state", "ownership"))


def test_plan_load_rebuild_loads_everything():
    counts = {table: 999 for table in LOAD_ORDER}
    plan = plan_load(counts, rebuild=True)
    assert set(plan.values()) == {"load"}


def test_read_clean_table_preserves_opeid_and_types(tmp_path):
    csv = tmp_path / "institution.csv"
    csv.write_text(
        "unitid,opeid,name,city,state_code,zip,latitude,longitude,ownership_id,"
        "locale,median_earnings_10yr,median_earnings_6yr,grad_debt_median\n"
        "100654,00100200,Alabama A & M University,Normal,AL,35762,34.783368,"
        "-86.568502,1,12,40628.0,27851.0,31000.0\n"
        ",00100999,Broken Row,X,ZZ,00000,,,,,,,\n"
    )
    frame = read_clean_table(csv, "institution")
    # unitid is nullable integer (Int64) with a missing value on row 1
    assert str(frame["unitid"].dtype) == "Int64"
    assert pd.isna(frame.loc[1, "unitid"])
    assert frame.loc[0, "unitid"] == 100654
    # text columns keep leading zeros and are stripped
    assert frame.loc[0, "opeid"] == "00100200"
    assert frame.loc[1, "zip"] == "00000"
    assert frame.loc[0, "name"] == "Alabama A & M University"
    # numeric columns parse to floats
    assert frame.loc[0, "median_earnings_10yr"] == pytest.approx(40628.0)
    assert pd.isna(frame.loc[1, "median_earnings_10yr"])


def test_mysql_ready_converts_missing_to_none():
    frame = pd.DataFrame({
        "unitid": pd.array([1, pd.NA], dtype="Int64"),
        "earnings": [1000.0, float("nan")],
    })
    ready = mysql_ready(frame)
    assert ready.loc[0, "unitid"] == 1
    assert ready.loc[1, "unitid"] is None
    assert pd.isna(ready.loc[1, "earnings"]) or ready.loc[1, "earnings"] is None
