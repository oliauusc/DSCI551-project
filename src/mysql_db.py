"""Cached MySQL connectivity and parameterized query helpers.

All statement execution funnels through run_query/fetch_scalar, which bind
named parameters via SQLAlchemy `text()`. User-entered values must only ever
appear in the params mapping — never by string interpolation into SQL.
Identifier names (tables/columns) come from fixed constants in src.queries.
"""
from __future__ import annotations

import time

import pandas as pd
from sqlalchemy import URL, create_engine, text
from sqlalchemy.engine import Engine

from src.config import mysql_config

_ENGINE: Engine | None = None


class MySQLNotConfigured(RuntimeError):
    """Raised when no usable MySQL credentials are present."""


def reset_engine() -> None:
    """Forget the cached engine (used by tests and reconfiguration)."""
    global _ENGINE
    _ENGINE = None


def get_engine() -> Engine:
    global _ENGINE
    if _ENGINE is None:
        cfg = mysql_config()
        if not cfg.is_complete:
            raise MySQLNotConfigured(
                "MySQL is not configured. Add the [mysql] section to "
                ".streamlit/secrets.toml (see .streamlit/secrets.example.toml) "
                "or set the MYSQL_USER / MYSQL_PASSWORD environment variables."
            )
        url = URL.create(
            "mysql+pymysql",
            username=cfg.user,
            password=cfg.password,
            host=cfg.host,
            port=cfg.port,
            database=cfg.database,
            query={"charset": "utf8mb4"},
        )
        _ENGINE = create_engine(url, pool_pre_ping=True, pool_recycle=3600)
    return _ENGINE


def run_query(sql: str, params: dict | None = None) -> pd.DataFrame:
    """Execute one parameterized statement and return the rows as a DataFrame."""
    return pd.read_sql(text(sql), get_engine(), params=params or {})


def run_query_timed(sql: str, params: dict | None = None) -> tuple[pd.DataFrame, float]:
    """Run one parameterized query and also return its wall time in ms."""
    started = time.perf_counter()
    frame = run_query(sql, params)
    return frame, (time.perf_counter() - started) * 1000


def fetch_scalar(sql: str, params: dict | None = None):
    with get_engine().connect() as conn:
        return conn.execute(text(sql), params or {}).scalar()


def execute_statements(statements: list[str]) -> None:
    """Run DDL/DML statements one per transaction (no parameters)."""
    engine = get_engine()
    with engine.begin() as conn:
        for statement in statements:
            statement = statement.strip()
            if statement:
                conn.execute(text(statement))


def check_connection() -> bool:
    """Cheap liveness probe used by the app's connection status."""
    return fetch_scalar("SELECT 1") == 1
