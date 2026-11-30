"""Create the seven-table schema and load the cleaned CSVs into MySQL.

Usage (from the repo root):
  python -m src.load_mysql             # create-if-missing; load only empty tables
  python -m src.load_mysql --rebuild   # DESTRUCTIVE: drop the database, recreate, reload

Loading is rerunnable: tables that already contain rows are skipped, and the
loader never uses pandas `if_exists="replace"` (which would drop FK-constrained
tables). The only destructive path is --rebuild.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from src import mysql_db
from src.config import DATA_CLEAN_DIR, SQL_DIR
from src.queries import LOAD_ORDER

INT_COLUMNS = {
    "state": [],
    "ownership": ["ownership_id"],
    "institution": ["unitid", "ownership_id", "locale"],
    "institution_year": ["unitid", "academic_year", "enrollment"],
    "field": [],
    "credential_level": ["cred_level"],
    "program": ["unitid", "cred_level", "graduates", "earnings_count_1yr"],
}

# Columns that must stay text (leading zeros / no numeric coercion), matching
# the notebook's cleaning step.
TEXT_COLUMNS = {
    "state": ["state_code", "name"],
    "ownership": ["label"],
    "institution": ["opeid", "name", "city", "state_code", "zip"],
    "institution_year": [],
    "field": ["cip4", "title"],
    "credential_level": ["label"],
    "program": ["cip4"],
}


def read_clean_table(csv_path: Path, table: str) -> pd.DataFrame:
    """Read one cleaned CSV with the notebook's dtypes (Int64 for nullable ints)."""
    frame = pd.read_csv(csv_path, dtype="string", low_memory=False)
    for column in INT_COLUMNS.get(table, []):
        if column in frame.columns:
            values = pd.to_numeric(frame[column], errors="coerce")
            frame[column] = values.round().astype("Int64")
    for column in TEXT_COLUMNS.get(table, []):
        if column in frame.columns:
            frame[column] = frame[column].str.strip()
    for column in frame.columns:
        if column in INT_COLUMNS.get(table, []) or column in TEXT_COLUMNS.get(table, []):
            continue
        frame[column] = pd.to_numeric(frame[column], errors="coerce")
    return frame


def mysql_ready(frame: pd.DataFrame) -> pd.DataFrame:
    """Convert pandas/NumPy missing values to None so PyMySQL sends NULLs."""
    result = frame.copy()
    for column in result.columns:
        if pd.api.types.is_integer_dtype(result[column].dtype):
            result[column] = result[column].astype(object).where(result[column].notna(), None)
    return result.replace({np.nan: None})


def plan_load(existing_counts: dict[str, int], rebuild: bool = False) -> dict[str, str]:
    """Pure decision helper: 'load' or 'skip' per table.

    Idempotent by default: any table that already has rows is skipped, so
    reruns never duplicate or replace constrained data. Only --rebuild
    (fresh empty database) loads everything.
    """
    return {
        table: ("load" if (rebuild or existing_counts.get(table, 0) == 0) else "skip")
        for table in LOAD_ORDER
    }


def _split_sql_script(script: str) -> list[str]:
    """Split a SQL script into statements, tolerating ';' inside comments.

    '--' comments are removed to end-of-line FIRST (our SQL never embeds '--'
    in a string literal), so comment text can never split a statement.
    """
    stripped = "\n".join(line.split("--", 1)[0] for line in script.splitlines())
    return [statement.strip() for statement in stripped.split(";") if statement.strip()]


def create_schema(engine, rebuild: bool = False) -> None:
    from sqlalchemy import text

    schema_sql = (SQL_DIR / "01_create_schema.sql").read_text()
    if rebuild:
        database = engine.url.database
        with engine.begin() as conn:
            conn.execute(text(f"DROP DATABASE IF EXISTS `{database}`"))
            conn.execute(
                text(
                    f"CREATE DATABASE `{database}` CHARACTER SET utf8mb4 "
                    "COLLATE utf8mb4_unicode_ci"
                )
            )
        # Pool connections still point at the dropped database.
        engine.dispose()
    statements = [
        s
        for s in _split_sql_script(schema_sql)
        if not s.upper().startswith(("CREATE DATABASE", "USE "))
    ]
    with engine.begin() as conn:
        for statement in statements:
            conn.execute(text(statement))


def apply_final_indexes(engine) -> None:
    """Create the selected final indexes that do not already exist."""
    from sqlalchemy import text

    with engine.begin() as conn:
        existing = {
            row[0]
            for row in conn.execute(
                text(
                    "SELECT DISTINCT index_name FROM information_schema.statistics "
                    "WHERE table_schema = :schema"
                ),
                {"schema": engine.url.database},
            )
        }
        for statement in _split_sql_script((SQL_DIR / "02_final_indexes.sql").read_text()):
            index_name = statement.split()[2]
            if index_name not in existing:
                conn.execute(text(statement))


def load_tables(engine, data_dir: Path, rebuild: bool = False) -> dict[str, int]:
    from sqlalchemy import text

    existing_counts = {}
    with engine.connect() as conn:
        for table in LOAD_ORDER:
            try:
                existing_counts[table] = conn.execute(text(f"SELECT COUNT(*) FROM `{table}`")).scalar()
            except Exception:
                existing_counts[table] = 0

    plan = plan_load(existing_counts, rebuild=rebuild)
    loaded: dict[str, int] = {}
    for table in LOAD_ORDER:
        action = plan[table]
        if action == "skip":
            print(f"Skipping {table}: already has {existing_counts[table]:,} rows (--rebuild to reload).")
            loaded[table] = existing_counts[table]
            continue
        csv_path = data_dir / f"{table}.csv"
        if not csv_path.is_file():
            raise FileNotFoundError(f"Cleaned CSV not found for {table!r}: {csv_path}")
        frame = mysql_ready(read_clean_table(csv_path, table))
        frame.to_sql(table, con=engine, if_exists="append", index=False, chunksize=2000)
        loaded[table] = len(frame)
        print(f"Loaded {len(frame):,} rows into {table}.")
    return loaded


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--rebuild",
        action="store_true",
        help="DESTRUCTIVE: drop the database, recreate the schema, reload all tables",
    )
    parser.add_argument("--data-dir", type=Path, default=DATA_CLEAN_DIR)
    args = parser.parse_args(argv)

    engine = mysql_db.get_engine()
    create_schema(engine, rebuild=args.rebuild)
    if args.rebuild:
        print(f"Rebuilt database {engine.url.database!r} from sql/01_create_schema.sql")
    load_tables(engine, args.data_dir, rebuild=args.rebuild)
    apply_final_indexes(engine)
    print("Final indexes verified (sql/02_final_indexes.sql).")

    with engine.begin() as conn:
        from sqlalchemy import text

        for table in LOAD_ORDER:
            conn.execute(text(f"ANALYZE TABLE `{table}`"))
    print("ANALYZE TABLE complete.")


if __name__ == "__main__":
    main()
