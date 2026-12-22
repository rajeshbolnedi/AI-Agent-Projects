"""Step 5: ask Groq for a 3-line summary of the result table.

The model sees the question and the result rows.
It does not see the full dataset.
The summary must use the numbers in the result, not invented totals.
"""

from __future__ import annotations

import json
import re
from typing import Any

from data_analyst_agent.llm.client import ask_text

SUMMARY_SYSTEM_PROMPT = """
You write a short insight summary for a business question.
You receive the question and the result table from code that already ran.
Write exactly 3 lines.
Use only numbers that appear in the result table.
Do not invent extra totals, regions, or causes.
Do not add a title, bullets, or numbering.
""".strip()


class SummaryError(Exception):
    """The model reply was not a 3-line summary."""


def write_summary(question: str, result: dict[str, Any]) -> list[str]:
    """Return exactly 3 summary lines based on the result table."""
    payload = {
        "question": question,
        "columns": result.get("columns") or [],
        "rows": result.get("rows") or [],
    }
    raw = ask_text(
        SUMMARY_SYSTEM_PROMPT,
        json.dumps(payload, indent=2),
        max_tokens=256,
    )
    lines = parse_summary_lines(raw)
    if len(lines) != 3:
        raise SummaryError(f"Expected 3 summary lines, got {len(lines)}.")
    return lines


def parse_summary_lines(raw: str) -> list[str]:
    text = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL | re.IGNORECASE)
    lines = []
    for line in text.splitlines():
        cleaned = line.strip().lstrip("-* ").strip()
        cleaned = re.sub(r"^\d+[\).\s]+", "", cleaned).strip()
        if cleaned:
            lines.append(cleaned)
    return lines[:3] if len(lines) > 3 else lines
