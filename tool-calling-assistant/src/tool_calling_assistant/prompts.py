"""Load prompt text from the project prompts folder."""

from __future__ import annotations

from tool_calling_assistant.config import PROJECT_ROOT


def load_prompt(filename: str) -> str:
    path = PROJECT_ROOT / "prompts" / filename
    text = path.read_text(encoding="utf-8").strip()
    if not text:
        raise ValueError(f"Prompt file is empty: {path}")
    return text


SYSTEM_PROMPT = load_prompt("system_prompt.txt")
