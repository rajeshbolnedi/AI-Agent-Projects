"""Step 2: call Tavily and collect the top results for each search query.

This file only searches. It does not fetch full pages or write a report.
"""

from __future__ import annotations

from typing import Any

import httpx

from research_agent.config import Settings, get_settings


class SearchCallError(Exception):
    """A Tavily search request failed."""

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def collect_search_results(
    queries: list[str],
    settings: Settings | None = None,
) -> list[dict[str, Any]]:
    """Search once for each query and return a flat list of hits."""
    settings = settings or get_settings()
    if not queries:
        raise ValueError("queries is empty")

    hits: list[dict[str, Any]] = []
    for query in queries:
        hits.extend(search_web(query, settings))
    return hits


def search_web(query: str, settings: Settings | None = None) -> list[dict[str, Any]]:
    """Call Tavily for one query and keep title, url, snippet, and score."""
    settings = settings or get_settings()
    cleaned_query = query.strip()
    if not cleaned_query:
        raise ValueError("query is empty")
    if not settings.tavily_api_key:
        raise ValueError("TAVILY_API_KEY is missing. Add it to .env.")

    payload = {
        "query": cleaned_query,
        "search_depth": "basic",
        "max_results": settings.tavily_max_results,
        "include_answer": False,
        "include_raw_content": False,
    }
    url = f"{settings.tavily_base_url.rstrip('/')}/search"
    headers = {
        "Authorization": f"Bearer {settings.tavily_api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=settings.tavily_timeout_seconds) as client:
            response = client.post(url, json=payload, headers=headers)
            if response.is_error:
                raise SearchCallError(
                    f"Tavily returned HTTP {response.status_code}: {response.text[:500]}"
                )
            data = response.json()
    except httpx.HTTPError as exc:
        raise SearchCallError(f"Tavily request failed: {exc}") from exc

    return parse_search_hits(cleaned_query, data)


def parse_search_hits(query: str, data: dict[str, Any]) -> list[dict[str, Any]]:
    """Keep only hits that have a URL. Step 3 will clean pages later."""
    hits: list[dict[str, Any]] = []
    for item in data.get("results") or []:
        if not isinstance(item, dict):
            continue
        url = str(item.get("url") or "").strip()
        if not url:
            continue
        hits.append(
            {
                "query": query,
                "title": str(item.get("title") or "").strip(),
                "url": url,
                "snippet": str(item.get("content") or "").strip(),
                "score": item.get("score"),
            }
        )
    return hits
