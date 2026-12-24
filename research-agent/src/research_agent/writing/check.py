"""Step 6: say so when sources disagree or a claim has no support.

Our code checks citation numbers. The model looks for disagreements
between facts. This file does not search or write the first draft.
"""

from __future__ import annotations

import json
import time
from typing import Any

from research_agent.config import Settings, get_settings
from research_agent.guardrails.citations import find_citation_problems
from research_agent.llm.client import ModelCallError, ask_text
from research_agent.prompts import load_prompt

CHECK_SYSTEM_PROMPT = load_prompt("check_prompt.txt")

def check_report(
    question: str,
    report_text: str,
    facts: list[dict[str, Any]],
    sources: list[str],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Run code checks, then ask the model about disagreements."""
    settings = settings or get_settings()
    notes = find_citation_problems(report_text, sources)
    model_notes = ask_model_check(question, report_text, facts, settings)
    disagreements = model_notes.get("disagreements") or []
    missing_support = list(notes) + list(model_notes.get("missing_support") or [])
    ok = not disagreements and not missing_support
    return {
        "ok": ok,
        "disagreements": disagreements,
        "missing_support": missing_support,
        "summary": format_check_summary(ok, disagreements, missing_support),
    }


def ask_model_check(
    question: str,
    report_text: str,
    facts: list[dict[str, Any]],
    settings: Settings,
) -> dict[str, list[str]]:
    lines = [f"QUESTION: {question}", "", "REPORT:", report_text, "", "FACTS:"]
    for item in facts:
        citation = item.get("citation")
        prefix = f"[{citation}] " if citation else ""
        lines.append(f"- {prefix}{item.get('fact')} ({item.get('source_url')})")
    user_message = "\n".join(lines)
    try:
        raw_text = ask_text(CHECK_SYSTEM_PROMPT, user_message, settings, max_tokens=800)
    except ModelCallError as exc:
        if "429" not in exc.detail:
            raise
        time.sleep(12)
        raw_text = ask_text(CHECK_SYSTEM_PROMPT, user_message, settings, max_tokens=800)
    return parse_check_notes(raw_text)


def parse_check_notes(raw_text: str) -> dict[str, list[str]]:
    payload = _load_json_object(raw_text)
    return {
        "disagreements": _string_list(payload.get("disagreements")),
        "missing_support": _string_list(payload.get("missing_support")),
    }


def format_check_summary(
    ok: bool,
    disagreements: list[str],
    missing_support: list[str],
) -> str:
    if ok:
        return "No disagreements found. The report claims have support."
    lines = ["The check found problems."]
    for item in disagreements:
        lines.append(f"- Disagreement: {item}")
    for item in missing_support:
        lines.append(f"- Missing support: {item}")
    return "\n".join(lines)


def append_check_markdown(markdown: str, check: dict[str, Any]) -> str:
    return markdown.rstrip() + "\n\n## Check\n\n" + check["summary"] + "\n"


def _string_list(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    items: list[str] = []
    for item in value:
        text = " ".join(str(item).split())
        if text:
            items.append(text)
    return items


def _load_json_object(raw_text: str) -> dict:
    text = raw_text.strip()
    start = text.find("{")
    if start == -1:
        raise ValueError("model reply did not contain a JSON object")
    candidate = text[start:]
    if candidate.endswith("```"):
        candidate = candidate[: -3].strip()
    last_error = None
    payload = None
    for suffix in ("", "}", "]}"):
        try:
            payload = json.loads(candidate + suffix)
            break
        except json.JSONDecodeError as exc:
            last_error = exc
    if payload is None:
        return {"disagreements": [], "missing_support": ["The check reply was not valid JSON."]}
    if not isinstance(payload, dict):
        return {"disagreements": [], "missing_support": ["The check reply was not a JSON object."]}
    return payload
