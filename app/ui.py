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


PINK = "#F06AA6"
TEAL = "#42C7BD"
LIGHT_PINK = "#FFB3D5"
LIGHT_TEAL = "#8DE5DC"
LAVENDER = "#B78CFF"
MUTED = "#B8C4C7"

# Semantic accents: pink = MySQL / interaction / baseline;
# teal = Firestore / success / optimized; lavender = third category.


def accent_label(label: str, color: str = PINK) -> None:
    """Small colored eyebrow label above a section heading."""
    st.markdown(
        f'<span style="color:{color};font-size:0.78rem;font-weight:700;'
        f'letter-spacing:0.08em;">{label}</span>',
        unsafe_allow_html=True,
    )


def accent_heading(text: str, color: str) -> None:
    """Section heading with a colored accent word (used for store comparisons)."""
    st.markdown(
        f'<h3 style="color:{color};margin:0.4rem 0 0.2rem 0;">{text}</h3>',
        unsafe_allow_html=True,
    )


def apply_brand_styles() -> None:
    """Restrained dark pink-and-teal polish on top of the native theme.

    Kept deliberately minimal: background gradients, heading accents, metric
    cards, and the primary-button treatment. The theme in
    .streamlit/config.toml handles the rest natively.
    """
    st.markdown(
        """
        <style>
        .stApp {
            background:
                radial-gradient(
                    circle at 92% 3%,
                    rgba(240, 106, 166, 0.10),
                    transparent 24rem
                ),
                radial-gradient(
                    circle at 8% 92%,
                    rgba(66, 199, 189, 0.08),
                    transparent 26rem
                ),
                #0f1416;
        }

        h1 {
            letter-spacing: -0.035em;
        }

        h1::after {
            content: "";
            display: block;
            width: 96px;
            height: 4px;
            margin-top: 0.55rem;
            border-radius: 999px;
            background: linear-gradient(
                90deg,
                #f06aa6 0%,
                #42c7bd 100%
            );
        }

        h2 {
            color: #ffb3d5;
            margin-top: 2.25rem;
        }

        h3 {
            color: #8de5dc;
        }

        div[data-testid="stMetric"] {
            padding: 1rem 1.1rem;
            border: 1px solid #304246;
            border-radius: 16px;
            background: linear-gradient(
                145deg,
                rgba(240, 106, 166, 0.08),
                rgba(66, 199, 189, 0.08)
            );
        }

        div[data-testid="stMetricValue"] {
            color: #8de5dc;
        }

        section[data-testid="stSidebar"] {
            border-right: 1px solid rgba(66, 199, 189, 0.25);
        }

        div.stButton > button[kind="primary"] {
            border: 0;
            color: white;
            font-weight: 650;
            background: linear-gradient(
                90deg,
                #e65b9b,
                #2dafaa
            );
            box-shadow: 0 6px 18px rgba(240, 106, 166, 0.16);
        }

        div.stButton > button[kind="primary"]:hover {
            box-shadow: 0 8px 24px rgba(66, 199, 189, 0.22);
            transform: translateY(-1px);
        }

        code {
            color: #8de5dc;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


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
