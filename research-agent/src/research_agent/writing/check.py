"""Step 6: say so when sources disagree or a claim has no support.

Our code checks citation numbers. The model looks for disagreements
between facts. This file does not search or write the first draft.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from research_agent.config import Settings, get_settings
from research_agent.llm.client import ModelCallError, ask_text

CHECK_SYSTEM_PROMPT = """You check a research report against its facts.

Rules:
- Return JSON only. No markdown. No extra words.
- Use this shape: {"disagreements": ["..."], "missing_support": ["..."]}
- Put a note in disagreements when two facts conflict.
- Put a note in missing_support when a report claim is not supported by the facts.
- If you find no problem, return empty lists.
- Do not invent new facts.
"""

CITATION_RE = re.compile(r"\[(\d+)\]")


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


def find_citation_problems(report_text: str, sources: list[str]) -> list[str]:
    """Find missing citations and citation numbers that have no source."""
    problems: list[str] = []
    citations = [int(item) for item in CITATION_RE.findall(report_text or "")]
    if not citations:
        problems.append("The report has no numbered citations.")

    source_count = len(sources)
    for number in citations:
        if number < 1 or number > source_count:
            problems.append(f"Citation [{number}] has no matching source.")

    for sentence in _sentences(report_text):
        if CITATION_RE.search(sentence):
            continue
        if len(sentence.split()) < 6:
            continue
        problems.append(f"This claim has no citation: {sentence}")
    return problems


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


def _sentences(report_text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", (report_text or "").strip())
    return [part.strip() for part in parts if part.strip()]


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
