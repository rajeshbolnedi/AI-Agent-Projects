"""Pick Groq or Ollama from settings and return the raw provider reply."""

from __future__ import annotations

from typing import Any

from tool_calling_assistant.config import Settings
from tool_calling_assistant.llm.groq_client import ask_groq
from tool_calling_assistant.llm.local_llm import ask_ollama


def ask_provider(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    settings: Settings,
) -> dict[str, Any]:
    if settings.llm_provider == "groq":
        return ask_groq(messages, tools, settings)
    if settings.llm_provider == "ollama":
        return ask_ollama(messages, tools, settings)
    raise ValueError(f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Use groq or ollama.")
