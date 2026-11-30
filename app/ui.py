"""Shared Streamlit helpers: import bootstrap, connection status, friendly errors."""
from __future__ import annotations

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import streamlit as st

from src import config, firebase_db, mysql_db

MYSQL_SETUP_HINT = (
    "Add the `[mysql]` section to `.streamlit/secrets.toml` (copy "
    "`.streamlit/secrets.example.toml`) or set the MYSQL_USER / MYSQL_PASSWORD "
    "environment variables, then create and load the database:\n"
    "```\npython -m src.load_mysql\n```"
)


def mysql_status() -> tuple[bool, str]:
    """(ok, human-readable detail) for the MySQL connection."""
    try:
        mysql_db.check_connection()
    except mysql_db.MySQLNotConfigured as exc:
        return False, str(exc)
    except Exception as exc:  # unreachable server, bad password, etc.
        return False, f"MySQL server unreachable: {exc}"
    return True, f"Connected to `{config.mysql_config().database}`"


def firebase_status() -> tuple[bool, str]:
    """(ok, human-readable detail) for the Firestore demo connection."""
    try:
        client = firebase_db.get_client()
        count = len(firebase_db.list_institutions(client))
    except firebase_db.FirebaseNotConfigured as exc:
        return False, str(exc)
    except Exception as exc:  # bad key, unreachable project, missing index...
        return False, f"Firestore unreachable: {exc}"
    return True, (
        f"Connected; {count} institutions in `{firebase_db.INSTITUTIONS_COLLECTION}`"
    )


def show_sql(label: str, sql: str, params: dict) -> None:
    """Expander with the exact SQL and bound parameters behind a live result."""
    with st.expander(f"SQL — {label}"):
        st.code(sql, language="sql")
        if params:
            st.caption("Bound parameters (values are never interpolated into the SQL):")
            st.json(params, expanded=False)
        else:
            st.caption("This query takes no parameters.")


def duration_caption(milliseconds: float, rows: int) -> None:
    st.caption(f"Live query — {rows:,} rows in {milliseconds:.1f} ms.")


class PageStopped(Exception):
    """Raised by stop_page() when Streamlit's st.stop() is unavailable.

    Inside a real Streamlit script run, st.stop() raises internally and the
    fallback below is never reached; outside one (tests, bare import) it is
    a no-op, so the fallback keeps pages from running half-built.
    """


def stop_page() -> None:
    st.stop()
    raise PageStopped()


def require_mysql() -> None:
    """Show the friendly setup message and stop the page if MySQL is unavailable."""
    ok, detail = mysql_status()
    if ok:
        return
    st.warning(
        "**MySQL is unavailable, so this page cannot run live queries.**\n\n"
        f"{detail}\n\n{MYSQL_SETUP_HINT}"
    )
    stop_page()
