"""Step 3: ask Groq to write Python or SQL from the schema.

The model sees the schema and the question.
It returns a language and a code snippet.
Our code, not the model, runs that snippet.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from data_analyst_agent.data.load import source_kind
from data_analyst_agent.data.schema import build_schema_text
from data_analyst_agent.llm.client import ask_text

CODE_SYSTEM_PROMPT = """
You write analysis code for a CSV file or a SQLite database.
You receive a schema, not the full dataset.
Return JSON only, with this shape:
{"language": "sql" or "python", "code": "..."}

SQL rules:
- Use SELECT or WITH only.
- Do not write, delete, or change the data.
- For a CSV file, the table name is sales.
- For a SQLite file, the table names are sales and products.

Python rules:
- pandas is already available as pd. Do not import anything.
- Do not open files, delete files, write files, or use the network.
- For a CSV file, the DataFrame is named df.
- For a SQLite file, the DataFrames are named sales and products.
- Assign the final answer to a variable named result.
- result must be a DataFrame, Series, number, or short table.

Write code that answers the question. Do not invent column names.
If a previous attempt failed, use the error message to fix the code.
""".strip()


class CodeWriteError(Exception):
    """The model reply could not be read as analysis code."""


def write_analysis_code(
    path: str | Path,
    question: str,
    previous_language: str | None = None,
    previous_code: str | None = None,
    error: str | None = None,
) -> dict[str, Any]:
    """Ask Groq for Python or SQL that answers the question.

    If error is set, this is a repair attempt. Groq sees the failed code
    and the sandbox error, then writes a new snippet.
    """
    file_path = Path(path)
    schema_text = build_schema_text(file_path)
    kind = source_kind(file_path)
    parts = [
        schema_text,
        "",
        f"File kind: {kind}",
        f"Question: {question}",
    ]
    if error:
        parts.extend(
            [
                "",
                "The previous code failed. Fix it.",
                f"Previous language: {previous_language or 'unknown'}",
                "Previous code:",
                previous_code or "",
                "Error:",
                error,
            ]
        )
    parts.append("Return JSON only.")
    user_message = "\n".join(parts)
    raw = ask_text(CODE_SYSTEM_PROMPT, user_message, max_tokens=1024)
    parsed = parse_code_reply(raw)
    parsed["raw"] = raw
    parsed["question"] = question
    parsed["source"] = str(file_path)
    return parsed


def parse_code_reply(raw: str) -> dict[str, str]:
    """Read language and code from the model reply."""
    text = _strip_thinking(raw).strip()
    payload = _extract_json_object(text)
    if payload is not None:
        language = str(payload.get("language") or "").strip().lower()
        code = str(payload.get("code") or "").strip()
        if language in {"sql", "python"} and code:
            return {"language": language, "code": _strip_fences(code)}

    fenced = _extract_fenced_code(text)
    if fenced:
        language, code = fenced
        return {"language": language, "code": code}

    raise CodeWriteError("Could not read Python or SQL from the model reply.")


def _strip_thinking(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)


def _extract_json_object(text: str) -> dict[str, Any] | None:
    cleaned = _strip_fences(text)
    try:
        payload = json.loads(cleaned)
        if isinstance(payload, dict):
            return payload
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        return None
    try:
        payload = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return payload if isinstance(payload, dict) else None


def _extract_fenced_code(text: str) -> tuple[str, str] | None:
    match = re.search(
        r"```(sql|python)\s*(.*?)```",
        text,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if not match:
        return None
    return match.group(1).lower(), match.group(2).strip()


def _strip_fences(text: str) -> str:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json|sql|python)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()
