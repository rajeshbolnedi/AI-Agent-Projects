"""Load prompt text from the project prompts folder."""

from __future__ import annotations

from supervisor_workflow.config import PROJECT_ROOT


def load_prompt(filename: str) -> str:
    path = PROJECT_ROOT / "prompts" / filename
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Prompt file is empty: {path}")
    return text