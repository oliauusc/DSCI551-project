"""Smoke test: every module and Streamlit page imports and starts cleanly.

With credentials absent (forced by conftest), each page must take its
friendly-unavailable path instead of crashing — in bare mode that means the
import either completes or stops via Streamlit's StopException.
"""
import importlib

import pytest

CORE_MODULES = [
    "src.config",
    "src.mysql_db",
    "src.queries",
    "src.firebase_db",
    "src.artifacts",
    "src.load_mysql",
    "app.ui",
]

PAGES = [
    "app.streamlit_app",  # Overview entry page
    "app.pages.1_Institution_Explorer",
    "app.pages.2_Trends",
    "app.pages.3_Programs",
    "app.pages.4_Firestore_Demo",
    "app.pages.5_Physical_Design",
]


@pytest.mark.parametrize("module", CORE_MODULES + PAGES)
def test_module_imports_and_starts(module):
    import sys

    # Re-import the target only; never evict src.* — other modules hold
    # references to those objects, and stale duplicates break monkeypatching.
    if module.startswith("app."):
        sys.modules.pop(module, None)
    try:
        importlib.import_module(module)
    except Exception as exc:
        # Streamlit pages legitimately stop execution when a database is
        # unavailable; anything else is a failure.
        assert type(exc).__name__ in {"StopException", "PageStopped"}, (
            f"{module} failed: {exc!r}")


def test_physical_design_page_runs_on_artifacts():
    """The only no-database page must fully render from committed artifacts."""
    importlib.import_module("app.pages.5_Physical_Design")  # smoke above covers it;
    # here we assert the page's inputs really resolve in this repo.
    from src import artifacts

    perf = artifacts.load_table(artifacts.PERFORMANCE_TABLE)
    assert perf is not None, "table_performance_experiments.csv missing from artifacts/"
    validation = artifacts.validate_performance_table(perf)
    assert validation["valid"], validation["messages"]
    assert artifacts.find_figure(artifacts.ER_FIGURE) is not None
    assert len(artifacts.plan_excerpts()) >= 8
