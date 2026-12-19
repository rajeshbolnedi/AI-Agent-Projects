"""Collect the tools into one list the model can later receive."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FuturesTimeout
from typing import Any

from pydantic import BaseModel, ValidationError

from tool_calling_assistant.tools.calculator import CALCULATOR_TOOL
from tool_calling_assistant.tools.calendar import CALENDAR_TOOL
from tool_calling_assistant.tools.weather import WEATHER_TOOL

TOOLS: dict[str, dict[str, Any]] = {
    CALCULATOR_TOOL["name"]: CALCULATOR_TOOL,
    WEATHER_TOOL["name"]: WEATHER_TOOL,
    CALENDAR_TOOL["name"]: CALENDAR_TOOL,
}


def validate_tool_arguments(name: str, arguments: dict[str, Any]) -> BaseModel:
    """Step 3 gate: check the model's arguments before any tool runs.

    If the arguments are valid, return the Pydantic object.
    If they are invalid, raise ValidationError and do not run the tool.
    """
    tool = TOOLS.get(name)
    if tool is None:
        raise ValueError(f"Unknown tool '{name}'. Available tools: {', '.join(TOOLS)}.")

    args_model: type[BaseModel] = tool["args_model"]
    return args_model.model_validate(arguments)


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


def format_validation_error(exc: ValidationError) -> str:
    details = "; ".join(
        f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
        for err in exc.errors()
    )
    return f"Invalid arguments: {details}"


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
