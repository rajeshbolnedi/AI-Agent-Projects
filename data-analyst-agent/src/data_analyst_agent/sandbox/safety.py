"""Step 6: block unsafe operations before analysis code runs.

The model may write Python or SQL. Our code decides what is allowed.
Blocked:
- network calls
- file deletes
- writes to the dataset or any other file
- imports and other escape hatches
"""

from __future__ import annotations

import ast
import re

BLOCKED_PYTHON_NAMES = {
    "open",
    "eval",
    "exec",
    "compile",
    "__import__",
    "input",
    "breakpoint",
    "getattr",
    "setattr",
    "delattr",
    "globals",
    "locals",
    "vars",
}

BLOCKED_PYTHON_ATTRS = {
    "remove",
    "unlink",
    "rmtree",
    "removedirs",
    "rmdir",
    "rename",
    "replace",
    "system",
    "popen",
    "urlopen",
    "request",
    "get",
    "post",
    "put",
    "delete",
    "to_csv",
    "to_sql",
    "to_excel",
    "to_json",
    "to_pickle",
    "to_parquet",
    "write",
    "writelines",
    "read_csv",
    "read_sql",
    "read_excel",
    "read_json",
    "read_html",
    "read_pickle",
}

BLOCKED_SQL = re.compile(
    r"\b(insert|update|delete|drop|alter|create|attach|detach|copy|pragma|"
    r"replace|truncate|grant|revoke|merge|call|execute|load|install)\b",
    flags=re.IGNORECASE,
)


class UnsafeCodeError(Exception):
    """The code asked for a blocked operation."""


def check_code(language: str, code: str) -> None:
    """Raise UnsafeCodeError when the snippet is not allowed to run."""
    kind = language.strip().lower()
    if kind == "python":
        check_python(code)
        return
    if kind == "sql":
        check_sql(code)
        return
    raise UnsafeCodeError("language must be sql or python")


def check_python(code: str) -> None:
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise UnsafeCodeError(f"Python syntax error: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            raise UnsafeCodeError("Imports are blocked. pandas is already available as pd.")
        if isinstance(node, ast.Name) and node.id in BLOCKED_PYTHON_NAMES:
            raise UnsafeCodeError(f"Blocked Python name: {node.id}")
        if isinstance(node, ast.Attribute) and node.attr in BLOCKED_PYTHON_ATTRS:
            raise UnsafeCodeError(f"Blocked Python operation: {node.attr}")
        if isinstance(node, ast.Call):
            _check_call(node)


def check_sql(code: str) -> None:
    query = code.strip().rstrip(";").strip()
    if not query:
        raise UnsafeCodeError("SQL code is empty.")
    if ";" in query:
        raise UnsafeCodeError("Send one SQL statement.")
    first = query.lstrip("(").split(None, 1)[0].lower()
    if first not in {"select", "with"}:
        raise UnsafeCodeError("SQL must start with SELECT or WITH. Data stays read-only.")
    match = BLOCKED_SQL.search(query)
    if match:
        raise UnsafeCodeError(
            f"Blocked SQL operation: {match.group(1).upper()}. Data stays read-only."
        )


def _check_call(node: ast.Call) -> None:
    func = node.func
    if isinstance(func, ast.Name) and func.id in BLOCKED_PYTHON_NAMES:
        raise UnsafeCodeError(f"Blocked Python call: {func.id}")
    if isinstance(func, ast.Attribute) and func.attr in BLOCKED_PYTHON_ATTRS:
        raise UnsafeCodeError(f"Blocked Python call: {func.attr}")
