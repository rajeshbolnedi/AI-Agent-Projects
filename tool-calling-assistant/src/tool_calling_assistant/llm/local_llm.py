"""Send chat messages and tool schemas to a local Ollama model."""

from __future__ import annotations

from typing import Any

import httpx

from tool_calling_assistant.config import Settings
from tool_calling_assistant.llm.errors import ModelCallError


def ask_ollama(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    settings: Settings,
) -> dict[str, Any]:
    payload = {
        "model": settings.ollama_model,
        "messages": messages,
        # Same choice as Groq: with tools attached, the model may
        # answer with text or ask your code to run a tool.
        "tools": tools,
        "stream": False,
        "think": False,
    }
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    try:
        with httpx.Client(timeout=settings.ollama_timeout_seconds) as client:
            response = client.post(url, json=payload)
            if response.is_error:
                raise ModelCallError(
                    f"Ollama returned HTTP {response.status_code}: {response.text[:500]}"
                )
            data = response.json()
    except httpx.HTTPError as exc:
        raise ModelCallError(f"Ollama request failed: {exc}") from exc
    return {"message": data.get("message") or {}, "raw": data}
