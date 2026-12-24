"""Turn a provider reply into text or a tool-call request."""

from __future__ import annotations

import json
from typing import Any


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
