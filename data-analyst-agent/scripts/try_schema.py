"""Step 2 check: give Groq the schema, not the whole dataset.

This script:
1. builds a compact schema from the Step 1 profile
2. checks that the schema is smaller than the full table
3. asks Groq a question that can be answered from the schema alone
"""

from __future__ import annotations

import sys
from pathlib import Path

from data_analyst_agent.config import get_settings
from data_analyst_agent.data.load import DataLoadError, list_tables, load_source, source_kind
from data_analyst_agent.data.schema import (
    SCHEMA_SYSTEM_PROMPT,
    build_schema_text,
    schema_holds_back_full_table,
)
from data_analyst_agent.llm.client import ModelCallError, ask_text

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = [
    PROJECT_ROOT / "data" / "sample_sales.csv",
    PROJECT_ROOT / "data" / "sample_sales.sqlite",
]
SCHEMA_QUESTION = (
    "Which columns have missing values? "
    "Answer with the column names only. "
    "If every column is complete, say none."
)


def full_table_text(path: Path) -> str:
    """Return the full table as text, so we can compare sizes."""
    kind = source_kind(path)
    if kind == "csv":
        return path.read_text(encoding="utf-8")
    frames = []
    for table in list_tables(path):
        frame = load_source(path, table=table)
        frames.append(f"Table: {table}\n{frame.to_csv(index=False)}")
    return "\n".join(frames)


def check_schema(path: Path) -> str:
    print("=" * 60)
    print("FILE:", path)
    schema_text = build_schema_text(path)
    full_text = full_table_text(path)
    print("\n=== Schema sent to the model ===")
    print(schema_text)
    print("\n=== Size check ===")
    print(f"Full table characters: {len(full_text)}")
    print(f"Schema characters:     {len(schema_text)}")
    held_back = schema_holds_back_full_table(schema_text, full_text)
    print("Schema is smaller than the full table:", held_back)
    if "1040" in schema_text:
        raise SystemExit("Schema leaked a later sales row. It should show sample rows only.")
    if not held_back:
        raise SystemExit("Schema is not smaller than the full table.")
    return schema_text


def ask_about_schema(schema_text: str) -> None:
    print("\n=== Groq sees only the schema ===")
    print("QUESTION:", SCHEMA_QUESTION)
    answer = ask_text(
        SCHEMA_SYSTEM_PROMPT,
        f"{schema_text}\n\nQuestion: {SCHEMA_QUESTION}",
    )
    print("ANSWER:", answer)


def main() -> None:
    sources = [Path(item) for item in sys.argv[1:]] or DEFAULT_SOURCES
    settings = get_settings()
    try:
        for path in sources:
            schema_text = check_schema(path)
            if not settings.groq_api_key:
                print("\nSchema check passed. Add GROQ_API_KEY to .env, then run this script again to ask Groq.")
                continue
            ask_about_schema(schema_text)
            print()
    except (DataLoadError, ModelCallError, ValueError) as exc:
        print(f"Step 2 failed: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
