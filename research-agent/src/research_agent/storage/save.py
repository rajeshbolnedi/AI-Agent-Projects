"""Save each finished report as a Markdown file."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from research_agent.config import PROJECT_ROOT

REPORTS_DIR = PROJECT_ROOT / "reports"


def save_report_markdown(question: str, markdown: str) -> Path:
    """Write the report to reports/ and return the file path."""
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = _slug(question)
    path = REPORTS_DIR / f"{stamp}-{slug}.md"
    path.write_text(markdown, encoding="utf-8")
    return path


def _slug(question: str) -> str:
    text = re.sub(r"[^a-z0-9]+", "-", question.lower()).strip("-")
    return (text[:40] or "report").strip("-")
