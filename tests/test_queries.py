"""Seven-table workload queries executed against the SQLite fixture."""
import pytest

from src import queries


def test_q1_public_earnings_by_state(sqlite_mysql):
    sql, params = queries.workload("q1_public_earnings_by_state")
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q1_public_earnings_by_state"]
    # Only CA has >= 10 public institutions.
    assert len(df) == 1
    assert df.loc[0, "state_code"] == "CA"
    assert df.loc[0, "institutions"] == 11
    assert df.loc[0, "avg_of_institution_medians"] == pytest.approx(56000)


def test_q2_cost_and_debt_by_state_ownership(sqlite_mysql):
    sql, params = queries.workload("q2_cost_and_debt_by_state_ownership", year=2022)
    assert params["year"] == 2022
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q2_cost_and_debt_by_state_ownership"]
    # Groups under 5 institutions (CA private, NY public) are filtered out.
    assert len(df) == 1
    assert df.loc[0, "state_code"] == "CA" and df.loc[0, "ownership"] == "Public"
    assert df.loc[0, "avg_net_price"] == pytest.approx(15005)


def test_q3_selective_high_earning(sqlite_mysql):
    sql, params = queries.workload("q3_selective_high_earning_institutions")
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q3_selective_high_earning_institutions"]
    # 11 CA publics (admission 0.10-0.20) + 2 NY publics (0.20) qualify.
    assert len(df) == 13
    assert df.loc[0, "unitid"] == 3001  # highest earnings 61000 first
    assert (df["admission_rate"] < 0.30).all()
    assert (df["median_earnings_10yr"] > 50000).all()


def test_q4_tuition_trend(sqlite_mysql):
    sql, params = queries.workload("q4_tuition_trend_by_ownership")
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q4_tuition_trend_by_ownership"]
    assert sorted(df["academic_year"]) == [2005, 2022, 2022]
    public_2022 = df[(df["academic_year"] == 2022) & (df["ownership"] == "Public")].iloc[0]
    assert public_2022["institutions"] == 13  # 11 CA + 2 NY
    assert public_2022["avg_in_state_tuition"] == pytest.approx(9850)


def test_q5_bachelors_fields(sqlite_mysql):
    sql, params = queries.workload("q5_bachelors_fields_earnings_debt")
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q5_bachelors_fields_earnings_debt"]
    assert len(df) == 1  # only CIP 1409 has >= 10 qualifying programs
    row = df.iloc[0]
    assert row["cip4"] == "1409"
    assert row["reporting_programs"] == 11
    assert row["avg_of_program_earnings_medians"] == pytest.approx(95000)
    assert row["avg_of_program_debt_medians"] == pytest.approx(20500)


def test_q6_programs_at_institution(sqlite_mysql):
    sql, params = queries.workload("q6_programs_at_institution", unitid=1000)
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q6_programs_at_institution"]
    # 31 eligible programs (30 cred-5 cycle + the cred-3 1409 program) -> LIMIT 25
    assert len(df) == 25
    assert df.loc[0, "median_earnings_1yr"] == pytest.approx(90000)  # highest first
    assert df["median_earnings_1yr"].notna().all()


def test_q7_best_value_for_field(sqlite_mysql):
    sql, params = queries.workload("q7_best_value_for_field", cip4="5202", minimum_graduates=20)
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q7_best_value_for_field"]
    # The debt-NULL program is excluded; two qualify, best ratio first.
    assert len(df) == 2
    assert df.loc[0, "earnings_debt_ratio"] == pytest.approx(4.0)
    assert df.loc[1, "earnings_debt_ratio"] == pytest.approx(2.0)


def test_q5_interactive_thresholds_and_limit(sqlite_mysql):
    sql, params = queries.q5_bachelors_fields_interactive(minimum_programs=10, top_n=25)
    assert params == {"minimum_programs": 10, "top_n": 25}
    df = queries.mysql_db.run_query(sql, params)
    assert len(df) == 1  # only CIP 1409 has >= 10 qualifying programs
    assert df.loc[0, "reporting_programs"] == 11

    sql, params = queries.q5_bachelors_fields_interactive(minimum_programs=20, top_n=25)
    assert queries.mysql_db.run_query(sql, params).empty

    sql, params = queries.q5_bachelors_fields_interactive(minimum_programs=10, top_n=1)
    assert len(queries.mysql_db.run_query(sql, params)) == 1


def test_q6_interactive_respects_limit(sqlite_mysql):
    sql, params = queries.q6_programs_interactive(1000, top_n=5)
    assert params == {"unitid": 1000, "top_n": 5}
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == queries.EXPECTED_COLUMNS["q6_programs_at_institution"]
    assert len(df) == 5
    assert df.loc[0, "median_earnings_1yr"] == pytest.approx(90000)


def test_workload_defaults_match_notebook_export():
    assert queries.DEFAULT_PARAMS["q2_cost_and_debt_by_state_ownership"] == {"year": 2022}
    assert queries.DEFAULT_PARAMS["q3_selective_high_earning_institutions"] == {
        "year": 2022, "admission_threshold": 0.30, "earnings_threshold": 50000,
    }
    assert queries.DEFAULT_PARAMS["q6_programs_at_institution"] == {"unitid": 104151}
    assert queries.DEFAULT_PARAMS["q7_best_value_for_field"] == {
        "cip4": "5202", "minimum_graduates": 20,
    }
    assert set(queries.WORKLOAD_QUERIES) == set(queries.EXPECTED_COLUMNS)


def test_explorer_query_filters_and_columns(sqlite_mysql):
    sql, params = queries.institution_explorer_query(
        states=["CA"], ownership_id=2, academic_year=2022,
        max_admission_rate=0.6, min_earnings=40000, row_limit=50,
    )
    df = queries.mysql_db.run_query(sql, params)
    assert list(df.columns) == [
        "unitid", "name", "state_code", "ownership", "academic_year",
        "admission_rate", "median_earnings_10yr", "tuition_in_state",
        "completion_rate_4yr",
    ]
    assert len(df) == 1  # only the CA private institution matches ownership 2
    assert df.loc[0, "unitid"] == 2000
    assert df.loc[0, "academic_year"] == 2022


def test_explorer_query_binds_user_values_as_parameters():
    hostile = "CA'; DROP TABLE institution; --"
    sql, params = queries.institution_explorer_query(states=[hostile], row_limit=10)
    assert ":state_0" in sql
    assert hostile not in sql
    assert params["state_0"] == hostile
    assert params["row_limit"] == 10


def test_option_queries(sqlite_mysql):
    states = queries.distinct_states()
    assert list(states["state_code"]) == ["AZ", "CA", "NY"]
    assert queries.institution_name(1000) == "CA Public 0"
    assert queries.institution_name(999999) is None
    matches = queries.search_institutions("CA Public", limit=5)
    assert len(matches) == 5
    assert list(queries.ownership_labels()["ownership_id"]) == [1, 2, 3]
    fields = queries.list_fields()
    assert set(fields["cip4"]) == {"1409", "5202", "1107"}
    counts = queries.database_row_counts()
    totals = dict(zip(counts["table_name"], counts["row_count"]))
    assert totals["institution"] == 14
    assert totals["program"] == 45
    assert set(totals) == set(queries.TABLE_NAMES)
