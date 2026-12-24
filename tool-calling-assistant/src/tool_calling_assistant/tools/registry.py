"""Collect the tools into one list the model can later receive."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import Any

from tool_calling_assistant.guardrails.arguments import validate_tool_arguments
from tool_calling_assistant.tools.calculator import CALCULATOR_TOOL
from tool_calling_assistant.tools.calendar import CALENDAR_TOOL
from tool_calling_assistant.tools.weather import WEATHER_TOOL

TOOLS: dict[str, dict[str, Any]] = {
    CALCULATOR_TOOL["name"]: CALCULATOR_TOOL,
    WEATHER_TOOL["name"]: WEATHER_TOOL,
    CALENDAR_TOOL["name"]: CALENDAR_TOOL,
}


def run_tool(
    name: str,
    arguments: dict[str, Any],
    timeout_seconds: int = 10,
) -> str:
    """Step 4: validate first, then run the matching Python handler.

    Step 6 adds a timeout so a stuck tool cannot hang the loop.
    """
    parsed = validate_tool_arguments(name, arguments)
    handler = TOOLS[name]["handler"]
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(handler, parsed.model_dump())
        try:
            return future.result(timeout=timeout_seconds)
        except FuturesTimeout as exc:
            raise TimeoutError(f"timed out after {timeout_seconds}s") from exc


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
