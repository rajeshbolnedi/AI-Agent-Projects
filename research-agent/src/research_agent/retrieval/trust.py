"""Rank sources by trust. Docs and papers come above forums."""

from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

HIGH_TRUST_HOSTS = (
    "arxiv.org",
    "doi.org",
    "pubmed.ncbi.nlm.nih.gov",
    "nature.com",
    "science.org",
    "acm.org",
    "ieee.org",
    "nih.gov",
)
DOC_HOST_PARTS = (
    "docs.",
    "developer.",
    "readthedocs.io",
)
LOW_TRUST_HOSTS = (
    "linkedin.com",
    "reddit.com",
    "quora.com",
    "medium.com",
    "facebook.com",
    "x.com",
    "twitter.com",
    "tiktok.com",
)


def trust_score(url: str) -> int:
    """Return a higher number for docs and papers, and a lower number for forums."""
    host = (urlparse(url).netloc or "").lower()
    if host.startswith("www."):
        host = host[4:]

    if any(host == item or host.endswith("." + item) for item in HIGH_TRUST_HOSTS):
        return 100
    if host.endswith(".gov") or host.endswith(".edu"):
        return 90
    if any(part in host for part in DOC_HOST_PARTS):
        return 80
    if any(host == item or host.endswith("." + item) for item in LOW_TRUST_HOSTS):
        return 20
    return 50


def trust_label(score: int) -> str:
    if score >= 80:
        return "high"
    if score <= 20:
        return "low"
    return "medium"


def rank_pages(pages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Sort kept pages so extract_facts() reads stronger sources first."""
    ranked: list[dict[str, Any]] = []
    for index, page in enumerate(pages):
        item = dict(page)
        score = trust_score(str(page.get("url") or ""))
        item["trust_score"] = score
        item["trust_label"] = trust_label(score)
        item["_order"] = index
        ranked.append(item)
    ranked.sort(key=lambda item: (-item["trust_score"], item["_order"]))
    for item in ranked:
        item.pop("_order", None)
    return ranked
