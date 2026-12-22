"""Step 2: turn a profile into a compact schema for the model.

The model sees:
- column names and types
- missing-value counts
- a few sample rows

The model does not see the full table. The full CSV or SQLite file stays on disk.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from data_analyst_agent.data.profile import SAMPLE_ROWS, profile_source

SCHEMA_SYSTEM_PROMPT = (
    "You are a data analyst. You receive a schema, not the full dataset. "
    "Answer only from the schema. If the schema does not contain the fact, "
    "say that the schema is not enough. Do not invent rows, totals, or column names."
)


def build_schema_text(path: str | Path, table: str | None = None) -> str:
    """Profile the file, then return the schema text Groq will read."""
    profile = profile_source(path, table=table)
    return format_schema(profile)


def format_schema(profile: dict[str, Any]) -> str:
    """Turn a Step 1 profile into schema text."""
    if profile["kind"] == "csv":
        return "\n".join(
            [
                "This is a schema, not the full dataset.",
                f"Source: {Path(profile['source']).name}",
                "Kind: csv",
                "",
                _format_table_schema(profile, table_name=None),
            ]
        )

    parts = [
        "This is a schema, not the full dataset.",
        f"Source: {Path(profile['source']).name}",
        "Kind: sqlite",
        f"Tables: {', '.join(item['table'] for item in profile['tables'])}",
    ]
    for item in profile["tables"]:
        parts.append("")
        parts.append(_format_table_schema(item, table_name=item["table"]))
    return "\n".join(parts)


def schema_holds_back_full_table(schema_text: str, full_text: str) -> bool:
    """True when the schema is smaller than the full file and is not a copy of it."""
    if not schema_text.strip() or not full_text.strip():
        return False
    if schema_text.strip() == full_text.strip():
        return False
    return len(schema_text) < len(full_text)


def _format_table_schema(profile: dict[str, Any], table_name: str | None) -> str:
    lines = []
    if table_name:
        lines.append(f"Table: {table_name}")
    lines.extend(
        [
            f"Rows: {profile['row_count']}",
            f"Columns: {profile['column_count']}",
            "Column details:",
        ]
    )
    for column in profile["columns"]:
        lines.append(
            f"- {column['name']} ({column['dtype']}), "
            f"missing {column['missing']} ({column['missing_pct']}%)"
        )
    lines.append(f"Sample rows: first {SAMPLE_ROWS} of {profile['row_count']}")
    for index, row in enumerate(profile["sample_rows"], start=1):
        cells = []
        for key, value in row.items():
            shown = "(missing)" if value is None or pd.isna(value) else value
            cells.append(f"{key}={shown}")
        lines.append(f"{index}. " + ", ".join(cells))
    return "\n".join(lines)
