"""Send chat messages and tool schemas to Groq."""

from __future__ import annotations

from typing import Any

import httpx

from tool_calling_assistant.config import Settings
from tool_calling_assistant.llm.errors import ModelCallError


def ask_groq(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    settings: Settings,
) -> dict[str, Any]:
    if not settings.groq_api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it to .env.")

    payload = {
        "model": settings.groq_model,
        "messages": messages,
        # Sending the tool list is what lets the model choose:
        # answer with text, or ask your code to run a tool.
        # tool_choice="auto" means the model makes that choice itself.
        "tools": tools,
        "tool_choice": "auto",
        "temperature": 0.2,
        "max_tokens": 512,
    }
    url = f"{settings.groq_base_url.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }
    try:
        with httpx.Client(timeout=settings.groq_timeout_seconds) as client:
            response = client.post(url, json=payload, headers=headers)
            if response.is_error:
                raise ModelCallError(
                    f"Groq returned HTTP {response.status_code}: {response.text[:500]}"
                )
            data = response.json()
    except httpx.HTTPError as exc:
        raise ModelCallError(f"Groq request failed: {exc}") from exc

    choice = (data.get("choices") or [{}])[0]
    return {"message": choice.get("message") or {}, "raw": data}
