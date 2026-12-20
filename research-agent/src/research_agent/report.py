"""Step 5: write a short report from the extracted facts, with numbered citations.

The model may only use the fact list. Our code builds the numbered source list
from the fact URLs. Step 6 checks disagreements after this file writes the draft.
"""

from __future__ import annotations

import time
from typing import Any

from research_agent.config import Settings, get_settings
from research_agent.llm.client import ModelCallError, ask_text

REPORT_SYSTEM_PROMPT = """You write a short research report.

Rules:
- Use ONLY the facts in the fact list.
- Every claim must end with a numbered citation, such as [1] or [2].
- Use the citation number that belongs to that fact.
- Do not add facts, numbers, or URLs that are not in the fact list.
- Write 2 to 4 short paragraphs.
- Do not write a Sources section. The program will add that.
"""


def write_report(
    question: str,
    facts: list[dict[str, str]],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Turn extracted facts into a cited report and a numbered source list."""
    settings = settings or get_settings()
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("question is empty")
    if not facts:
        raise ValueError("facts is empty")

    numbered_facts, sources = number_sources(facts)
    user_message = _build_report_prompt(cleaned_question, numbered_facts)
    report_text = _ask_for_report(user_message, settings)
    markdown = format_report_markdown(cleaned_question, report_text, sources)
    return {
        "question": cleaned_question,
        "report": report_text,
        "sources": sources,
        "numbered_facts": numbered_facts,
        "markdown": markdown,
    }


def number_sources(
    facts: list[dict[str, str]],
) -> tuple[list[dict[str, Any]], list[str]]:
    """Give each unique source URL a citation number: [1], [2], [3]."""
    sources: list[str] = []
    url_to_number: dict[str, int] = {}
    numbered_facts: list[dict[str, Any]] = []

    for item in facts:
        url = str(item.get("source_url") or "").strip()
        fact = str(item.get("fact") or "").strip()
        if not url or not fact:
            continue
        if url not in url_to_number:
            sources.append(url)
            url_to_number[url] = len(sources)
        numbered_facts.append(
            {
                "fact": fact,
                "source_url": url,
                "citation": url_to_number[url],
            }
        )
    if not numbered_facts:
        raise ValueError("facts is empty")
    return numbered_facts, sources


def format_report_markdown(question: str, report_text: str, sources: list[str]) -> str:
    """Add a numbered Sources section under the model report."""
    lines = [
        f"# {question}",
        "",
        report_text.strip(),
        "",
        "## Sources",
    ]
    for index, url in enumerate(sources, start=1):
        lines.append(f"[{index}] {url}")
    return "\n".join(lines)


def _build_report_prompt(question: str, numbered_facts: list[dict[str, Any]]) -> str:
    lines = [f"QUESTION: {question}", "", "FACTS:"]
    for item in numbered_facts:
        lines.append(f"- {item['fact']} [{item['citation']}]")
    return "\n".join(lines)


def _ask_for_report(user_message: str, settings: Settings) -> str:
    try:
        return ask_text(REPORT_SYSTEM_PROMPT, user_message, settings, max_tokens=800)
    except ModelCallError as exc:
        if "429" not in exc.detail:
            raise
        time.sleep(12)
        return ask_text(REPORT_SYSTEM_PROMPT, user_message, settings, max_tokens=800)
