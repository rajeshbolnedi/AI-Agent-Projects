"""Step 1: send a prompt to the model and read back plain text.

This file only talks to the model. It does not search the web.
"""

from __future__ import annotations

import httpx

from research_agent.config import Settings, get_settings


class ModelCallError(Exception):
    """A model request failed."""

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def ask_text(
    system_prompt: str,
    user_message: str,
    settings: Settings | None = None,
    max_tokens: int = 512,
) -> str:
    """Send one system prompt and one user message. Return the model text."""
    settings = settings or get_settings()
    if settings.llm_provider != "groq":
        raise ValueError(
            f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Step 1 uses groq."
        )
    return _ask_groq(system_prompt, user_message, settings, max_tokens)


def _ask_groq(
    system_prompt: str,
    user_message: str,
    settings: Settings,
    max_tokens: int,
) -> str:
    if not settings.groq_api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it to .env.")

    payload = {
        "model": settings.groq_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ],
        "temperature": 0.2,
        "max_tokens": max_tokens,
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
    message = choice.get("message") or {}
    text = (message.get("content") or "").strip()
    if not text:
        raise ModelCallError("Groq returned an empty reply.")
    return text
