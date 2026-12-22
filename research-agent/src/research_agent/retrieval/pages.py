"""Step 3: fetch search hits, clean the page text, and drop junk.

This file reads pages. It does not extract facts or write a report.
"""

from __future__ import annotations

from typing import Any
from urllib.parse import urldefrag, urlparse, urlunparse

import httpx
from bs4 import BeautifulSoup

from research_agent.config import Settings, get_settings

SKIP_TAGS = ("script", "style", "noscript", "svg", "iframe", "nav", "footer", "form")
HTML_TYPES = ("text/html", "application/xhtml+xml")
USER_AGENT = "research-agent/0.1 (learning project)"


def collect_pages(
    hits: list[dict[str, Any]],
    settings: Settings | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Fetch unique hits and keep only pages with enough clean text."""
    settings = settings or get_settings()
    pages: list[dict[str, Any]] = []
    dropped: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for hit in hits:
        url = str(hit.get("url") or "").strip()
        normalized = normalize_url(url)
        if not normalized:
            dropped.append(_dropped(hit, "missing_url"))
            continue
        if normalized in seen_urls:
            dropped.append(_dropped(hit, "duplicate_url"))
            continue
        seen_urls.add(normalized)

        try:
            html = fetch_html(url, settings)
            text = clean_html(html)
        except ValueError as exc:
            dropped.append(_dropped(hit, str(exc)))
            continue

        if len(text) < settings.min_page_chars:
            dropped.append(_dropped(hit, "too_short"))
            continue

        pages.append(
            {
                "query": hit.get("query") or "",
                "title": hit.get("title") or "",
                "url": url,
                "snippet": hit.get("snippet") or "",
                "text": text[: settings.max_page_chars],
            }
        )

    return {"pages": pages, "dropped": dropped}


def fetch_html(url: str, settings: Settings | None = None) -> str:
    """Download one URL and return HTML text."""
    settings = settings or get_settings()
    headers = {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml"}
    try:
        with httpx.Client(
            timeout=settings.page_timeout_seconds,
            follow_redirects=True,
            headers=headers,
        ) as client:
            response = client.get(url)
            if response.is_error:
                raise ValueError(f"http_{response.status_code}")
    except httpx.HTTPError as exc:
        raise ValueError("fetch_failed") from exc

    content_type = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
    if content_type and content_type not in HTML_TYPES:
        raise ValueError("not_html")
    html = response.text or ""
    if not html.strip():
        raise ValueError("empty_html")
    return html


def clean_html(html: str) -> str:
    """Turn HTML into plain text by removing tags and noisy sections."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(SKIP_TAGS):
        tag.decompose()
    text = soup.get_text(" ", strip=True)
    return " ".join(text.split())


def normalize_url(url: str) -> str:
    """Make http://Example.com/page/#top and https://example.com/page the same key."""
    cleaned = url.strip()
    if not cleaned:
        return ""
    without_fragment, _fragment = urldefrag(cleaned)
    parsed = urlparse(without_fragment)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    path = parsed.path.rstrip("/") or "/"
    return urlunparse(
        (parsed.scheme.lower(), parsed.netloc.lower(), path, "", parsed.query, "")
    )


def _dropped(hit: dict[str, Any], reason: str) -> dict[str, Any]:
    return {
        "url": hit.get("url") or "",
        "title": hit.get("title") or "",
        "reason": reason,
    }
