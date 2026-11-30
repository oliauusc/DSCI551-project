"""Artifact-path discovery and performance-table duplicate detection."""
import pandas as pd
import pytest

from src import artifacts


PERF_COLUMNS = [
    "experiment", "condition", "design", "table_index_mb", "median_ms",
    "q1_ms", "q3_ms", "min_ms", "max_ms", "rows_returned", "result_hash",
]


def _perf_rows():
    rows = []
    for condition in ("tight", "loose"):
        for design in ("a0_baseline", "a1_admission", "a2_year_admission", "a3_admission_year"):
            rows.append({
                "experiment": "A", "condition": condition, "design": design,
                "table_index_mb": 0.375, "median_ms": 10.0, "q1_ms": 9.0,
                "q3_ms": 11.0, "min_ms": 8.0, "max_ms": 12.0,
                "rows_returned": 54, "result_hash": "a" * 64,
            })
    for design in ("b0_structural_cip_index", "b1_cip_cred",
                   "b2_reversed_column_order", "b3_cip_cred_earnings"):
        rows.append({
            "experiment": "B", "condition": "cip4=5202", "design": design,
            "table_index_mb": 24.0, "median_ms": 5.0, "q1_ms": 4.0,
            "q3_ms": 6.0, "min_ms": 3.0, "max_ms": 7.0,
            "rows_returned": 20, "result_hash": "b" * 64,
        })
    return rows


@pytest.fixture
def artifact_root(tmp_path, monkeypatch):
    monkeypatch.setattr(artifacts, "ARTIFACTS_ROOT", tmp_path)
    (tmp_path / "results").mkdir()
    return tmp_path


def test_artifact_dir_resolves_repository_layout(artifact_root):
    assert artifacts.artifact_dir("results") == (artifact_root / "results").resolve()
    assert artifacts.artifact_dir("figures") is None  # not created yet


def test_missing_artifact_returns_none(artifact_root):
    assert artifacts.load_table(artifacts.PERFORMANCE_TABLE) is None
    assert artifacts.find_figure(artifacts.ER_FIGURE) is None
    assert artifacts.plan_excerpts() == []


def test_load_table_reads_export(artifact_root):
    frame = pd.DataFrame(_perf_rows())
    frame.to_csv(artifact_root / "results" / artifacts.PERFORMANCE_TABLE, index=False)
    loaded = artifacts.load_table(artifacts.PERFORMANCE_TABLE)
    assert loaded is not None
    assert len(loaded) == 12


def test_plan_excerpts_lists_sorted_files(artifact_root):
    plans = artifact_root / "query_plans"
    plans.mkdir()
    (plans / "experiment_b_b2_explain_analyze.txt").write_text("plan-b")
    (plans / "experiment_a_loose_a0_explain_analyze.txt").write_text("plan-a")
    names = [name for name, _ in artifacts.plan_excerpts()]
    assert names == sorted(names)
    assert len(names) == 2


def test_validate_performance_table_accepts_final_shape():
    validation = artifacts.validate_performance_table(pd.DataFrame(_perf_rows()))
    assert validation["valid"] is True
    assert validation["counts"] == {"A": 8, "B": 4}
    assert validation["duplicates"].empty
    assert validation["messages"] == []


def test_validate_performance_table_detects_duplicates():
    rows = _perf_rows()
    rows.append(dict(rows[1]))  # duplicate (A, tight, a1_admission)
    validation = artifacts.validate_performance_table(pd.DataFrame(rows))
    assert validation["valid"] is False
    assert len(validation["duplicates"]) == 2
    assert any("NOT averaged" in message for message in validation["messages"])
    assert validation["unique_rows"] == 12


def test_validate_performance_table_flags_missing_rows():
    rows = _perf_rows()[:11]  # dropped one Experiment B design
    validation = artifacts.validate_performance_table(pd.DataFrame(rows))
    assert validation["valid"] is False
    assert any("Experiment B: found 3 rows, expected 4" in m for m in validation["messages"])
    assert any("11 rows" in m for m in validation["messages"])
