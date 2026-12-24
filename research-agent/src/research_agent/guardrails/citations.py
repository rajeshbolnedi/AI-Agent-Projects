"""Code checks for report citations. The model does not own this check."""

from __future__ import annotations

import re

CITATION_RE = re.compile(r"\[(\d+)\]")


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


def _sentences(report_text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+", (report_text or "").strip())
    return [part.strip() for part in parts if part.strip()]
