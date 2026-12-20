"""Step 2: call Tavily and collect the top results for each search query.

This file only searches. It does not fetch full pages or write a report.
Repeated queries can be read from cache/search to cut cost.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

import httpx

from research_agent.config import PROJECT_ROOT, Settings, get_settings

CACHE_DIR = PROJECT_ROOT / "cache" / "search"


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

    cached = _read_cache(cleaned_query, settings)
    if cached is not None:
        return cached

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

    hits = parse_search_hits(cleaned_query, data)
    _write_cache(cleaned_query, settings, hits)
    return hits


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


def _cache_path(query: str, settings: Settings):
    key = f"{query.lower()}|{settings.tavily_max_results}"
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()
    return CACHE_DIR / f"{digest}.json"


def _read_cache(query: str, settings: Settings) -> list[dict[str, Any]] | None:
    if not settings.search_cache_enabled:
        return None
    path = _cache_path(query, settings)
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if isinstance(data, list):
        return data
    return None


def _write_cache(query: str, settings: Settings, hits: list[dict[str, Any]]) -> None:
    if not settings.search_cache_enabled:
        return
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    path = _cache_path(query, settings)
    path.write_text(json.dumps(hits, indent=2), encoding="utf-8")
