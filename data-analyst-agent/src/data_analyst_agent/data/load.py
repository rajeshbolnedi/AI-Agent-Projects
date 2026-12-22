"""Step 1: load a CSV file or a SQLite database into pandas.

The rest of the agent should not care which file type arrived.
Both paths return a pandas DataFrame.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

CSV_SUFFIXES = {".csv"}
SQLITE_SUFFIXES = {".sqlite", ".sqlite3", ".db"}


class DataLoadError(Exception):
    """The file could not be loaded."""


def source_kind(path: str | Path) -> str:
    suffix = Path(path).suffix.lower()
    if suffix in CSV_SUFFIXES:
        return "csv"
    if suffix in SQLITE_SUFFIXES:
        return "sqlite"
    raise DataLoadError(
        f"Unsupported file type '{suffix}'. Use a .csv, .sqlite, .sqlite3, or .db file."
    )


def list_tables(path: str | Path) -> list[str]:
    """Return table names from a SQLite file. CSV files have no tables."""
    file_path = Path(path)
    if source_kind(file_path) != "sqlite":
        return []
    _require_file(file_path)
    with sqlite3.connect(file_path) as connection:
        rows = connection.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        ).fetchall()
    return [row[0] for row in rows]


def load_source(path: str | Path, table: str | None = None) -> pd.DataFrame:
    """Load one CSV file, or one SQLite table, into a DataFrame."""
    file_path = Path(path)
    _require_file(file_path)
    kind = source_kind(file_path)
    if kind == "csv":
        if table:
            raise DataLoadError("A CSV file has no table name. Leave table empty.")
        return pd.read_csv(file_path)
    return _load_sqlite_table(file_path, table)


def _load_sqlite_table(path: Path, table: str | None) -> pd.DataFrame:
    tables = list_tables(path)
    if not tables:
        raise DataLoadError(f"No tables found in {path.name}.")
    chosen = table or tables[0]
    if chosen not in tables:
        available = ", ".join(tables)
        raise DataLoadError(
            f"Table '{chosen}' was not found in {path.name}. Available tables: {available}."
        )
    # Quote the table name so a name with spaces still works.
    query = f'SELECT * FROM "{chosen}"'
    with sqlite3.connect(path) as connection:
        return pd.read_sql_query(query, connection)


def _require_file(path: Path) -> None:
    if not path.exists():
        raise DataLoadError(f"File not found: {path}")
    if not path.is_file():
        raise DataLoadError(f"Not a file: {path}")
