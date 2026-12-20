"""Step 2: send messages and tool schemas to the model, then read the reply.

The model can answer in two ways:
1. normal text
2. a tool-call request: "please run calculator with these arguments"

This file only talks to the model. It does not run tools.
"""

from __future__ import annotations

import json
from typing import Any

import httpx

from tool_calling_assistant.config import Settings, get_settings

SYSTEM_PROMPT = (
    "You are a helpful assistant with three tools: calculator, get_weather, "
    "and list_calendar_events. Call a tool only when the user needs math, "
    "weather, or calendar events. Otherwise answer directly. "
    "Use the earlier conversation when the user asks a follow-up. "
    "If a tool returns an error, explain it simply. Do not invent weather or calendar data."
)


class ModelCallError(Exception):
    """A model request failed. The detail is for logs, not for the chat."""

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


def _parse_arguments(raw: Any) -> dict[str, Any]:
    if raw is None:
        return {}
    if isinstance(raw, dict):
        return raw
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return {}
        parsed = json.loads(text)
        if isinstance(parsed, dict):
            return parsed
    raise ValueError("tool arguments must be a JSON object")


def read_model_message(message: dict[str, Any]) -> dict[str, Any]:
    """Turn the provider reply into a small, readable result.

    The model, not this function, chooses one of two replies:
    1. answer with text          -> message["content"] is filled, tool_calls is empty
    2. ask your code to run a tool -> message["tool_calls"] lists the tool name and arguments

    This function only reads that choice. It does not run any tool.
    """
    tool_calls = []
    # If this list is non-empty, the model asked us to run a tool.
    # If it stays empty, the model answered with text in message["content"].
    for index, call in enumerate(message.get("tool_calls") or []):
        function = call.get("function") or call
        tool_calls.append(
            {
                "id": str(call.get("id") or f"call_{index + 1}"),
                "name": function.get("name") or call.get("name") or "",
                "arguments": _parse_arguments(
                    function.get("arguments", call.get("arguments", {}))
                ),
            }
        )
    return {
        "content": (message.get("content") or "").strip(),
        "tool_calls": tool_calls,
        "raw_message": message,
    }


def chat_messages(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Send a full conversation, including tool results, and read the reply."""
    settings = settings or get_settings()
    if settings.llm_provider == "groq":
        raw = _ask_groq(messages, tools, settings)
    elif settings.llm_provider == "ollama":
        raw = _ask_ollama(messages, tools, settings)
    else:
        raise ValueError(f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Use groq or ollama.")

    # After the model replies, read_model_message() checks whether it
    # answered with text or asked your code to run a tool.
    try:
        parsed = read_model_message(raw["message"])
    except (ValueError, json.JSONDecodeError) as exc:
        raise ModelCallError(f"Could not read model reply: {exc}") from exc
    parsed["provider"] = settings.llm_provider
    parsed["model"] = settings.active_model
    parsed["request"] = {"messages": messages, "tools": tools}
    return parsed


def ask_model(
    user_message: str,
    tools: list[dict[str, Any]],
    settings: Settings | None = None,
) -> dict[str, Any]:
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    return chat_messages(messages, tools, settings)


def _ask_groq(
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


def _ask_ollama(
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
