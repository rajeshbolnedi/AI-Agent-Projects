"""Ask the selected model, then parse text or a tool-call request.

This file orchestrates the model call. It does not run tools.
"""

from __future__ import annotations

import json
from typing import Any

from tool_calling_assistant.config import Settings, get_settings
from tool_calling_assistant.llm.errors import ModelCallError
from tool_calling_assistant.llm.model_factory import ask_provider
from tool_calling_assistant.llm.response_parser import read_model_message
from tool_calling_assistant.prompts import SYSTEM_PROMPT


def chat_messages(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]],
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Send a full conversation, including tool results, and read the reply."""
    settings = settings or get_settings()
    raw = ask_provider(messages, tools, settings)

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
