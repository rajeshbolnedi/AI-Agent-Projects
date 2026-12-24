"""Check model tool arguments before any tool runs."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ValidationError

from tool_calling_assistant.tools.calculator import CALCULATOR_TOOL
from tool_calling_assistant.tools.calendar import CALENDAR_TOOL
from tool_calling_assistant.tools.weather import WEATHER_TOOL

TOOLS_FOR_VALIDATION = {
    CALCULATOR_TOOL["name"]: CALCULATOR_TOOL,
    WEATHER_TOOL["name"]: WEATHER_TOOL,
    CALENDAR_TOOL["name"]: CALENDAR_TOOL,
}


def validate_tool_arguments(name: str, arguments: dict[str, Any]) -> BaseModel:
    """Step 3 gate: check the model's arguments before any tool runs."""
    tool = TOOLS_FOR_VALIDATION.get(name)
    if tool is None:
        raise ValueError(
            f"Unknown tool '{name}'. Available tools: {', '.join(TOOLS_FOR_VALIDATION)}."
        )
    args_model: type[BaseModel] = tool["args_model"]
    return args_model.model_validate(arguments)


def format_validation_error(exc: ValidationError) -> str:
    details = "; ".join(
        f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
        for err in exc.errors()
    )
    return f"Invalid arguments: {details}"
