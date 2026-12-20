"""Step 1: turn one research question into 3-5 search queries.

The model writes the queries. Our code checks that the list is usable.
This file does not call a search API.
"""

from __future__ import annotations

import json
import re

from research_agent.config import Settings, get_settings
from research_agent.llm.client import ask_text

QUERY_SYSTEM_PROMPT = """You turn one research question into web search queries.

Rules:
- Return JSON only. No markdown. No extra words.
- Use this shape: {"queries": ["query 1", "query 2", "query 3"]}
- Write 3 to 5 queries.
- Each query should look like text a person would type into a search box.
- Cover different angles of the same question.
- Do not answer the question.
"""


def plan_search_queries(question: str, settings: Settings | None = None) -> list[str]:
    """Ask the model for search queries, then keep a clean list of 3-5 strings."""
    settings = settings or get_settings()
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("question is empty")

    raw_text = ask_text(QUERY_SYSTEM_PROMPT, cleaned_question, settings)
    queries = parse_query_list(raw_text)
    return check_query_count(queries, settings)


def parse_query_list(raw_text: str) -> list[str]:
    """Read {"queries": [...]} from the model text."""
    payload = _load_json_object(raw_text)
    raw_queries = payload.get("queries")
    if not isinstance(raw_queries, list):
        raise ValueError('model reply must contain a "queries" list')

    queries: list[str] = []
    seen: set[str] = set()
    for item in raw_queries:
        if not isinstance(item, str):
            continue
        query = " ".join(item.split())
        key = query.lower()
        if not query or key in seen:
            continue
        seen.add(key)
        queries.append(query)
    return queries


def check_query_count(queries: list[str], settings: Settings) -> list[str]:
    """Keep the list only when it has MIN_QUERIES to MAX_QUERIES items."""
    count = len(queries)
    if count < settings.min_queries or count > settings.max_queries:
        raise ValueError(
            f"need {settings.min_queries}-{settings.max_queries} search queries, got {count}"
        )
    return queries


def _load_json_object(raw_text: str) -> dict:
    text = raw_text.strip()
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.DOTALL)
    if fenced:
        text = fenced.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start == -1 or end == -1 or end <= start:
            raise ValueError("model reply did not contain a JSON object")
        text = text[start : end + 1]

    try:
        payload = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ValueError(f"model reply was not valid JSON: {exc}") from exc
    if not isinstance(payload, dict):
        raise ValueError("model reply JSON must be an object")
    return payload
