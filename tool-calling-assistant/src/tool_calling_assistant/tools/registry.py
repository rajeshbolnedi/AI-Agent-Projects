"""Collect the tools into one list the model can later receive."""

from __future__ import annotations

from typing import Any

from tool_calling_assistant.tools.calculator import CALCULATOR_TOOL
from tool_calling_assistant.tools.calendar import CALENDAR_TOOL
from tool_calling_assistant.tools.weather import WEATHER_TOOL

TOOLS: dict[str, dict[str, Any]] = {
    CALCULATOR_TOOL["name"]: CALCULATOR_TOOL,
    WEATHER_TOOL["name"]: WEATHER_TOOL,
    CALENDAR_TOOL["name"]: CALENDAR_TOOL,
}


def list_tool_schemas() -> list[dict[str, Any]]:
    """Return the JSON tool list. The model sees this, not the Python functions."""
    schemas: list[dict[str, Any]] = []
    for tool in TOOLS.values():
        schemas.append(
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["parameters"],
                },
            }
        )
    return schemas
