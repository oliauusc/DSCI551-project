"""SQL workload queries for the seven-table database.

The seven WORKLOAD_QUERIES strings are copied verbatim from the final MySQL
notebook (sql/notebook_generated/ is the notebook's own export of them).
Helper functions wrap each query with its documented default parameters and
add the small option queries the Streamlit pages need.

Every user-entered value flows through named parameters (`:name`); only the
fixed table-name constants below are placed into SQL text directly.
"""
from __future__ import annotations

import pandas as pd

from src import mysql_db

TABLE_NAMES = [
    "state",
    "ownership",
    "institution",
    "institution_year",
    "field",
    "credential_level",
    "program",
]

# Parents before children, matching the notebook's load order and the FK graph.
LOAD_ORDER = [
    "state",
    "ownership",
    "institution",
    "institution_year",
    "field",
    "credential_level",
    "program",
]

WORKLOAD_QUERIES = {
    "q1_public_earnings_by_state": """
SELECT i.state_code, COUNT(*) AS institutions,
       ROUND(AVG(i.median_earnings_10yr), 0) AS avg_of_institution_medians
FROM institution i
WHERE i.ownership_id = 1 AND i.median_earnings_10yr IS NOT NULL
GROUP BY i.state_code
HAVING COUNT(*) >= 10
ORDER BY avg_of_institution_medians DESC
LIMIT 15
""",
    "q2_cost_and_debt_by_state_ownership": """
SELECT i.state_code, o.label AS ownership, COUNT(*) AS institutions,
       ROUND(AVG(y.net_price), 0) AS avg_net_price,
       ROUND(AVG(i.grad_debt_median), 0) AS avg_of_institution_debt_medians
FROM institution i
JOIN ownership o ON o.ownership_id = i.ownership_id
JOIN institution_year y ON y.unitid = i.unitid AND y.academic_year = :year
WHERE y.net_price IS NOT NULL OR i.grad_debt_median IS NOT NULL
GROUP BY i.state_code, o.label
HAVING COUNT(*) >= 5
ORDER BY i.state_code, o.label
""",
    "q3_selective_high_earning_institutions": """
SELECT i.unitid, i.name, i.state_code, o.label AS ownership,
       y.admission_rate, i.median_earnings_10yr
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
WHERE y.academic_year = :year
  AND y.admission_rate < :admission_threshold
  AND i.median_earnings_10yr > :earnings_threshold
ORDER BY i.median_earnings_10yr DESC
""",
    "q4_tuition_trend_by_ownership": """
SELECT y.academic_year, o.label AS ownership, COUNT(*) AS institutions,
       ROUND(AVG(y.tuition_in_state), 0) AS avg_in_state_tuition
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
WHERE y.tuition_in_state IS NOT NULL
GROUP BY y.academic_year, o.label
ORDER BY y.academic_year, o.label
""",
    "q5_bachelors_fields_earnings_debt": """
SELECT f.cip4, f.title, COUNT(*) AS reporting_programs,
       ROUND(AVG(p.median_earnings_1yr), 0) AS avg_of_program_earnings_medians,
       ROUND(AVG(p.median_debt), 0) AS avg_of_program_debt_medians
FROM program p
JOIN field f ON f.cip4 = p.cip4
WHERE p.cred_level = 3
  AND p.median_earnings_1yr IS NOT NULL
  AND p.median_debt IS NOT NULL
GROUP BY f.cip4, f.title
HAVING COUNT(*) >= 10
ORDER BY avg_of_program_earnings_medians DESC
LIMIT 25
""",
    "q6_programs_at_institution": """
SELECT i.name AS institution, f.cip4, f.title, c.label AS credential,
       p.graduates, p.median_debt, p.median_earnings_1yr
FROM program p
JOIN institution i ON i.unitid = p.unitid
JOIN field f ON f.cip4 = p.cip4
JOIN credential_level c ON c.cred_level = p.cred_level
WHERE p.unitid = :unitid AND p.median_earnings_1yr IS NOT NULL
ORDER BY p.median_earnings_1yr DESC
LIMIT 25
""",
    "q7_best_value_for_field": """
SELECT i.name, i.state_code, o.label AS ownership, f.title,
       p.graduates, p.median_earnings_1yr, p.median_debt,
       ROUND(p.median_earnings_1yr / NULLIF(p.median_debt, 0), 3) AS earnings_debt_ratio
FROM program p
JOIN institution i ON i.unitid = p.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
JOIN field f ON f.cip4 = p.cip4
WHERE p.cip4 = :cip4 AND p.cred_level = 3
  AND p.median_earnings_1yr IS NOT NULL
  AND p.median_debt > 0
  AND p.graduates >= :minimum_graduates
ORDER BY earnings_debt_ratio DESC
LIMIT 20
""",
}

# Defaults mirror artifacts/metadata/query_parameters.json from the final run.
DEFAULT_PARAMS = {
    "q1_public_earnings_by_state": {},
    "q2_cost_and_debt_by_state_ownership": {"year": 2022},
    "q3_selective_high_earning_institutions": {
        "year": 2022,
        "admission_threshold": 0.30,
        "earnings_threshold": 50000,
    },
    "q4_tuition_trend_by_ownership": {},
    "q5_bachelors_fields_earnings_debt": {},
    "q6_programs_at_institution": {"unitid": 104151},
    "q7_best_value_for_field": {"cip4": "5202", "minimum_graduates": 20},
}

EXPECTED_COLUMNS = {
    "q1_public_earnings_by_state": ["state_code", "institutions", "avg_of_institution_medians"],
    "q2_cost_and_debt_by_state_ownership": [
        "state_code",
        "ownership",
        "institutions",
        "avg_net_price",
        "avg_of_institution_debt_medians",
    ],
    "q3_selective_high_earning_institutions": [
        "unitid",
        "name",
        "state_code",
        "ownership",
        "admission_rate",
        "median_earnings_10yr",
    ],
    "q4_tuition_trend_by_ownership": [
        "academic_year",
        "ownership",
        "institutions",
        "avg_in_state_tuition",
    ],
    "q5_bachelors_fields_earnings_debt": [
        "cip4",
        "title",
        "reporting_programs",
        "avg_of_program_earnings_medians",
        "avg_of_program_debt_medians",
    ],
    "q6_programs_at_institution": [
        "institution",
        "cip4",
        "title",
        "credential",
        "graduates",
        "median_debt",
        "median_earnings_1yr",
    ],
    "q7_best_value_for_field": [
        "name",
        "state_code",
        "ownership",
        "title",
        "graduates",
        "median_earnings_1yr",
        "median_debt",
        "earnings_debt_ratio",
    ],
}


def workload(name: str, **overrides) -> tuple[str, dict]:
    """Return (sql, params) for a workload query, with optional param overrides."""
    params = dict(DEFAULT_PARAMS[name])
    params.update(overrides)
    return WORKLOAD_QUERIES[name].strip(), params


def q5_bachelors_fields_interactive(
    minimum_programs: int = 10, top_n: int = 25
) -> tuple[str, dict]:
    """Live Q5 variant: the notebook query with adjustable HAVING and LIMIT.

    Same aggregation as q5_bachelors_fields_earnings_debt; the reporting-program
    threshold and result count become bound parameters for the Programs page.
    """
    sql = """
SELECT f.cip4, f.title, COUNT(*) AS reporting_programs,
       ROUND(AVG(p.median_earnings_1yr), 0) AS avg_of_program_earnings_medians,
       ROUND(AVG(p.median_debt), 0) AS avg_of_program_debt_medians
FROM program p
JOIN field f ON f.cip4 = p.cip4
WHERE p.cred_level = 3
  AND p.median_earnings_1yr IS NOT NULL
  AND p.median_debt IS NOT NULL
GROUP BY f.cip4, f.title
HAVING COUNT(*) >= :minimum_programs
ORDER BY avg_of_program_earnings_medians DESC
LIMIT :top_n"""
    params = {"minimum_programs": int(minimum_programs), "top_n": int(top_n)}
    return sql.strip(), params


def institution_explorer_query(
    states: list[str] | None = None,
    ownership_id: int | None = None,
    academic_year: int | None = None,
    max_admission_rate: float | None = None,
    min_earnings: float | None = None,
    row_limit: int = 200,
) -> tuple[str, dict]:
    """The Institution Explorer query: Q3 plus optional state/ownership filters.

    Mirrors q3_selective_high_earning_institutions but lets the optional
    predicates degrade gracefully; every value is a bound named parameter.
    """
    clauses = ["y.admission_rate IS NOT NULL"]
    params: dict = {}
    if states:
        placeholders = []
        for i, state in enumerate(states):
            params[f"state_{i}"] = state
            placeholders.append(f":state_{i}")
        clauses.append(f"i.state_code IN ({', '.join(placeholders)})")
    if ownership_id is not None:
        clauses.append("i.ownership_id = :ownership_id")
        params["ownership_id"] = int(ownership_id)
    if academic_year is not None:
        clauses.append("y.academic_year = :academic_year")
        params["academic_year"] = int(academic_year)
    if max_admission_rate is not None:
        clauses.append("y.admission_rate <= :max_admission_rate")
        params["max_admission_rate"] = float(max_admission_rate)
    if min_earnings is not None:
        clauses.append("i.median_earnings_10yr >= :min_earnings")
        params["min_earnings"] = float(min_earnings)
    params["row_limit"] = int(row_limit)
    sql = f"""
SELECT i.unitid, i.name, i.state_code, o.label AS ownership,
       y.academic_year, y.admission_rate, i.median_earnings_10yr,
       y.tuition_in_state, y.completion_rate_4yr
FROM institution_year y
JOIN institution i ON i.unitid = y.unitid
JOIN ownership o ON o.ownership_id = i.ownership_id
WHERE {' AND '.join(clauses)}
ORDER BY i.median_earnings_10yr DESC
LIMIT :row_limit"""
    return sql.strip(), params


def q6_programs_interactive(unitid: int, top_n: int = 25) -> tuple[str, dict]:
    """Live Q6 variant: same joins as the notebook query, adjustable LIMIT.

    Used by the Firestore comparison panel so both stores return the same
    number of rows.
    """
    sql = """
SELECT i.name AS institution, f.cip4, f.title, c.label AS credential,
       p.graduates, p.median_debt, p.median_earnings_1yr
FROM program p
JOIN institution i ON i.unitid = p.unitid
JOIN field f ON f.cip4 = p.cip4
JOIN credential_level c ON c.cred_level = p.cred_level
WHERE p.unitid = :unitid AND p.median_earnings_1yr IS NOT NULL
ORDER BY p.median_earnings_1yr DESC
LIMIT :top_n"""
    return sql.strip(), {"unitid": int(unitid), "top_n": int(top_n)}


# ---- Small option queries used to populate page controls (live values) ----


def database_row_counts() -> pd.DataFrame:
    parts = " UNION ALL ".join(
        f"SELECT '{table}' AS table_name, COUNT(*) AS row_count FROM {table}"
        for table in TABLE_NAMES
    )
    return mysql_db.run_query(parts)


def distinct_states():
    return mysql_db.run_query(
        "SELECT s.state_code, s.name FROM state AS s ORDER BY s.state_code"
    )


def distinct_academic_years():
    return mysql_db.run_query(
        "SELECT DISTINCT academic_year FROM institution_year ORDER BY academic_year DESC"
    )


def ownership_labels():
    return mysql_db.run_query(
        "SELECT ownership_id, label FROM ownership ORDER BY ownership_id"
    )


def search_institutions(term: str, limit: int = 50):
    return mysql_db.run_query(
        """
SELECT unitid, name, city, state_code
FROM institution
WHERE name LIKE :pattern
ORDER BY name
LIMIT :lim
""",
        {"pattern": f"%{term}%", "lim": int(limit)},
    )


def institution_name(unitid: int) -> str | None:
    return mysql_db.fetch_scalar(
        "SELECT name FROM institution WHERE unitid = :unitid", {"unitid": int(unitid)}
    )


def list_fields():
    return mysql_db.run_query("SELECT cip4, title FROM field ORDER BY title")
