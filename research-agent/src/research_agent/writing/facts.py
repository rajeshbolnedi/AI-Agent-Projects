"""Step 4: ask the model to extract facts, each with its source URL.

The model reads one cleaned page at a time. Our code writes the real
page URL onto every fact. This file does not write the report.
"""

from __future__ import annotations

import json
import time
from typing import Any

from research_agent.config import Settings, get_settings
from research_agent.llm.client import ModelCallError, ask_text
from research_agent.retrieval.pages import normalize_url

FACT_SYSTEM_PROMPT = """You extract facts from one web page.

Rules:
- Return JSON only. No markdown. No extra words.
- Use this shape: {"facts": [{"fact": "one sentence", "source_url": "https://..."}]}
- Write 1 to 3 facts that help answer the research question.
- Each fact must be supported by the page text.
- Copy source_url exactly from the SOURCE_URL line.
- Do not invent facts, numbers, or URLs.
- If the page has no useful fact, return {"facts": []}.
- Close the JSON object with a final }.
"""


def extract_facts(
    question: str,
    pages: list[dict[str, Any]],
    settings: Settings | None = None,
) -> list[dict[str, str]]:
    """Extract facts from the first MAX_FACT_PAGES kept pages."""
    settings = settings or get_settings()
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("question is empty")
    if not pages:
        raise ValueError("pages is empty")

    facts: list[dict[str, str]] = []
    for index, page in enumerate(pages[: settings.max_fact_pages]):
        if index:
            time.sleep(2)
        facts.extend(extract_facts_from_page(cleaned_question, page, settings))
    return facts


def extract_facts_from_page(
    question: str,
    page: dict[str, Any],
    settings: Settings | None = None,
) -> list[dict[str, str]]:
    """Ask the model for facts from one page, then attach that page URL."""
    settings = settings or get_settings()
    source_url = str(page.get("url") or "").strip()
    page_text = str(page.get("text") or "").strip()[: settings.fact_page_chars]
    if not source_url or not page_text:
        return []

    user_message = (
        f"QUESTION: {question}\n"
        f"SOURCE_URL: {source_url}\n"
        f"PAGE_TITLE: {page.get('title') or ''}\n"
        f"PAGE_TEXT:\n{page_text}"
    )
    raw_text = _ask_for_facts(user_message, settings)
    try:
        return parse_fact_list(raw_text, source_url, settings.max_facts_per_page)
    except ValueError:
        raw_text = _ask_for_facts(user_message, settings)
        return parse_fact_list(raw_text, source_url, settings.max_facts_per_page)


def _ask_for_facts(user_message: str, settings: Settings) -> str:
    try:
        return ask_text(FACT_SYSTEM_PROMPT, user_message, settings, max_tokens=800)
    except ModelCallError as exc:
        if "429" not in exc.detail:
            raise
        time.sleep(12)
        return ask_text(FACT_SYSTEM_PROMPT, user_message, settings, max_tokens=800)


def parse_fact_list(
    raw_text: str,
    source_url: str,
    max_facts: int,
) -> list[dict[str, str]]:
    """Keep fact text from the model, and write the real page URL ourselves."""
    payload = _load_json_object(raw_text)
    raw_facts = payload.get("facts")
    if not isinstance(raw_facts, list):
        raise ValueError('model reply must contain a "facts" list')
    if not normalize_url(source_url):
        return []

    facts: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in raw_facts:
        if not isinstance(item, dict):
            continue
        fact = " ".join(str(item.get("fact") or "").split())
        if not fact:
            continue
        key = fact.lower()
        if key in seen:
            continue
        seen.add(key)
        # The model may mistype the URL. The page we fetched is the source of truth.
        facts.append({"fact": fact, "source_url": source_url})
        if len(facts) >= max_facts:
            break
    return facts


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
        raise ValueError(f"model reply was not valid JSON: {last_error}")
    if not isinstance(payload, dict):
        raise ValueError("model reply JSON must be an object")
    return payload
