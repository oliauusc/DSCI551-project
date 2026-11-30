"""Validated configuration for the College Scorecard project.

Credentials are never stored in the repo. Every setting resolves in order:
1. Environment variables (optionally loaded from a local `.env` file).
2. Streamlit secrets (`.streamlit/secrets.toml`) when running under Streamlit.

This module contains configuration only — no connections, no queries.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(REPO_ROOT / ".env")

DATA_CLEAN_DIR = REPO_ROOT / "data" / "cleaned"
SQL_DIR = REPO_ROOT / "sql"
DOCS_DIR = REPO_ROOT / "docs"

# Override with ARTIFACTS_ROOT if the notebook evidence lives elsewhere.
ARTIFACTS_ROOT = Path(os.environ.get("ARTIFACTS_ROOT", REPO_ROOT / "artifacts"))


@dataclass(frozen=True)
class MySQLConfig:
    host: str
    port: int
    user: str
    password: str
    database: str

    @property
    def is_complete(self) -> bool:
        return bool(self.user) and bool(self.database)


def _secret(section: str, key: str) -> str | None:
    """Read one value from .streamlit/secrets.toml if Streamlit is available."""
    try:
        import streamlit as st

        value = st.secrets[section][key]
        return None if value is None else str(value)
    except Exception:
        return None


def _setting(env_name: str, section: str, key: str, default: str = "") -> str:
    return os.environ.get(env_name) or _secret(section, key) or default


def mysql_config() -> MySQLConfig:
    port_raw = _setting("MYSQL_PORT", "mysql", "port", "3306")
    try:
        port = int(port_raw)
    except (TypeError, ValueError):
        port = 3306
    return MySQLConfig(
        host=_setting("MYSQL_HOST", "mysql", "host", "127.0.0.1"),
        port=port,
        user=_setting("MYSQL_USER", "mysql", "user"),
        password=_setting("MYSQL_PASSWORD", "mysql", "password"),
        database=_setting("MYSQL_DATABASE", "mysql", "database", "college_scorecard"),
    )


def normalize_private_key(private_key: str) -> str:
    """Expand the literal '\\n' newlines that TOML/JSON escaping introduces.

    Streamlit secrets and some JSON round-trips deliver the PEM key with
    backslash-n instead of real newlines, which breaks Certificate parsing.
    """
    return private_key.replace("\\n", "\n")


def _inline_service_account() -> dict | None:
    """Inline [firebase.service_account] mapping from Streamlit secrets, if any."""
    try:
        import streamlit as st

        inline = st.secrets.get("firebase", {}).get("service_account")
    except Exception:
        return None
    return dict(inline) if inline else None


def firebase_credentials() -> tuple[str | None, Any]:
    """Resolve Firebase credentials without importing firebase_admin.

    Returns (mode, payload) where mode is one of:
      "dict" — payload is a service-account mapping from inline Streamlit
               secrets ([firebase.service_account]), preferred for deployment.
      "file" — payload is a Path to a service-account JSON on disk.
      "adc"  — no explicit key; use GOOGLE_APPLICATION_CREDENTIALS /
               application-default credentials.
      (None, None) — Firebase is not configured.
    """
    inline = _inline_service_account()
    if inline:
        private_key = inline.get("private_key")
        if isinstance(private_key, str):
            inline["private_key"] = normalize_private_key(private_key)
        return "dict", inline

    raw_path = _setting("FIREBASE_SERVICE_ACCOUNT", "firebase", "service_account_path")
    if raw_path:
        path = Path(raw_path)
        return "file", (path if path.is_absolute() else REPO_ROOT / path)

    if os.environ.get("GOOGLE_APPLICATION_CREDENTIALS"):
        return "adc", None

    return None, None


def firebase_project_id() -> str | None:
    return _setting("FIREBASE_PROJECT_ID", "firebase", "project_id") or None
