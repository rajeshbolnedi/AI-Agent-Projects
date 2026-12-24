"""Worker process for Steps 3 and 6.

The parent process starts this file, sends JSON on stdin, and reads JSON on stdout.
This keeps a slow or broken snippet from freezing the main program.
Step 6 checks the code before it runs.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

import duckdb
import pandas as pd

from data_analyst_agent.data.load import list_tables, load_source, source_kind
from data_analyst_agent.guardrails.safety import check_code

MAX_RESULT_ROWS = 50
SAFE_BUILTINS = {
    "abs": abs,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "len": len,
    "list": list,
    "max": max,
    "min": min,
    "range": range,
    "round": round,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
}


def main() -> None:
    try:
        payload = json.loads(sys.stdin.read())
        result = run_payload(payload)
        print(json.dumps(result))
    except Exception as exc:  # noqa: BLE001 - worker must return a readable error
        print(json.dumps({"ok": False, "error": str(exc)}))
        raise SystemExit(1) from exc


def run_payload(payload: dict[str, Any]) -> dict[str, Any]:
    path = Path(payload["path"])
    language = str(payload["language"]).strip().lower()
    code = str(payload["code"])
    check_code(language, code)
    if language == "sql":
        frame = run_sql(path, code)
    elif language == "python":
        frame = run_python(path, code)
    else:
        raise ValueError("language must be sql or python")
    table = frame_to_table(frame)
    table["ok"] = True
    table["language"] = language
    return table


def run_sql(path: Path, code: str) -> pd.DataFrame:
    query = _single_select(code)
    kind = source_kind(path)
    if kind == "csv":
        connection = duckdb.connect()
        try:
            connection.register("sales", pd.read_csv(path))
            return connection.execute(query).df()
        finally:
            connection.close()

    uri = path.resolve().as_uri() + "?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        return pd.read_sql_query(query, connection)


def run_python(path: Path, code: str) -> pd.DataFrame:
    namespace: dict[str, Any] = {"pd": pd, "result": None}
    kind = source_kind(path)
    if kind == "csv":
        namespace["df"] = load_source(path)
    else:
        for table in list_tables(path):
            namespace[table] = load_source(path, table=table)
    exec(code, {"__builtins__": SAFE_BUILTINS}, namespace)  # noqa: S102 - Step 3 sandbox
    if "result" not in namespace or namespace["result"] is None:
        raise ValueError("Python code must assign the answer to result.")
    return to_frame(namespace["result"])


def to_frame(value: Any) -> pd.DataFrame:
    if isinstance(value, pd.DataFrame):
        return value
    if isinstance(value, pd.Series):
        name = value.name or "value"
        return value.rename(name).reset_index()
    if isinstance(value, (int, float, str, bool)):
        return pd.DataFrame([{"value": value}])
    raise ValueError("result must be a DataFrame, Series, number, or string.")


def frame_to_table(frame: pd.DataFrame) -> dict[str, Any]:
    clipped = frame.head(MAX_RESULT_ROWS)
    rows = []
    for record in clipped.to_dict(orient="records"):
        clean = {}
        for key, value in record.items():
            clean[str(key)] = _json_value(value)
        rows.append(clean)
    return {
        "columns": [str(column) for column in clipped.columns],
        "rows": rows,
        "row_count": int(len(frame)),
        "shown_rows": int(len(clipped)),
    }


def _single_select(code: str) -> str:
    query = code.strip().rstrip(";").strip()
    if not query:
        raise ValueError("SQL code is empty.")
    if ";" in query:
        raise ValueError("Send one SQL statement.")
    first = query.lstrip("(").split(None, 1)[0].lower()
    if first not in {"select", "with"}:
        raise ValueError("SQL must start with SELECT or WITH.")
    return query


def _json_value(value: Any) -> Any:
    if value is None or pd.isna(value):
        return None
    if hasattr(value, "item"):
        try:
            return value.item()
        except (ValueError, AttributeError):
            return str(value)
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


if __name__ == "__main__":
    main()
