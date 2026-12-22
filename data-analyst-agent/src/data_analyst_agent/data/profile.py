"""Step 1: profile a dataset before any model sees it.

The profile answers four questions:
1. What columns exist?
2. What type is each column?
3. How many values are missing?
4. What do the first few rows look like?

Later steps will send this profile to Groq. The full table stays on disk.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from data_analyst_agent.data.load import list_tables, load_source, source_kind

SAMPLE_ROWS = 5


def profile_dataframe(frame: pd.DataFrame) -> dict[str, Any]:
    """Build a profile for one table that is already in memory."""
    columns = []
    row_count = int(len(frame))
    for name in frame.columns:
        series = frame[name]
        missing = int(series.isna().sum())
        missing_pct = round((missing / row_count) * 100, 1) if row_count else 0.0
        columns.append(
            {
                "name": str(name),
                "dtype": str(series.dtype),
                "missing": missing,
                "missing_pct": missing_pct,
            }
        )
    sample_rows = []
    for record in frame.head(SAMPLE_ROWS).to_dict(orient="records"):
        clean = {}
        for key, value in record.items():
            clean[str(key)] = None if pd.isna(value) else value
        sample_rows.append(clean)
    return {
        "row_count": row_count,
        "column_count": int(len(frame.columns)),
        "columns": columns,
        "sample_rows": sample_rows,
    }


def profile_source(path: str | Path, table: str | None = None) -> dict[str, Any]:
    """Profile a CSV file, or one or more SQLite tables."""
    file_path = Path(path)
    kind = source_kind(file_path)
    if kind == "csv":
        frame = load_source(file_path)
        profile = profile_dataframe(frame)
        profile.update({"source": str(file_path), "kind": "csv", "table": None})
        return profile

    tables = [table] if table else list_tables(file_path)
    table_profiles = []
    for table_name in tables:
        frame = load_source(file_path, table=table_name)
        item = profile_dataframe(frame)
        item["table"] = table_name
        table_profiles.append(item)
    return {
        "source": str(file_path),
        "kind": "sqlite",
        "tables": table_profiles,
    }


def format_profile(profile: dict[str, Any]) -> str:
    """Turn a profile dict into text a person can read in the terminal."""
    if profile["kind"] == "csv":
        return _format_table_profile(profile, title=f"CSV: {profile['source']}")

    lines = [f"SQLite: {profile['source']}", f"Tables: {len(profile['tables'])}"]
    for item in profile["tables"]:
        lines.append("")
        lines.append(_format_table_profile(item, title=f"Table: {item['table']}"))
    return "\n".join(lines)


def _format_table_profile(profile: dict[str, Any], title: str) -> str:
    lines = [
        title,
        f"Rows: {profile['row_count']}",
        f"Columns: {profile['column_count']}",
        "",
        "Column                  Type        Missing    Missing %",
        "-" * 56,
    ]
    for column in profile["columns"]:
        lines.append(
            f"{column['name']:<22}  {column['dtype']:<10}  "
            f"{column['missing']:>7}    {column['missing_pct']:>7.1f}%"
        )
    lines.append("")
    lines.append(f"Sample rows (first {SAMPLE_ROWS}):")
    sample = pd.DataFrame(profile["sample_rows"])
    if sample.empty:
        lines.append("(no rows)")
    else:
        lines.append(sample.fillna("(missing)").to_string(index=False))
    return "\n".join(lines)
