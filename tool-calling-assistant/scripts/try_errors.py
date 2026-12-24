"""Step 6 check: tool failures become clear messages, then go back to the model."""

from __future__ import annotations

import json

from pydantic import ValidationError

from tool_calling_assistant.guardrails.errors import format_tool_error
from tool_calling_assistant.agents.loop import run_agent
from tool_calling_assistant.guardrails.arguments import validate_tool_arguments
from tool_calling_assistant.tools.weather import WeatherArgs


def show_local_errors() -> None:
    print("=== Local error messages, no model ===")
    try:
        validate_tool_arguments("calculator", {})
    except ValidationError as exc:
        print(format_tool_error("calculator", exc))

    print(format_tool_error("get_weather", TimeoutError("too slow")))
    print(format_tool_error("get_weather", RuntimeError("service down")))
    try:
        WeatherArgs.model_validate({"city": "  "})
    except ValidationError as exc:
        print(format_tool_error("get_weather", exc))


def show_live_error() -> None:
    print("\n=== Live: unknown city should fail, then the model should explain ===")
    result = run_agent("What's the weather in Atlantis-Not-A-Real-City?")
    print("STEPS:", result["steps"])
    print("STOPPED:", result["stopped_reason"])
    print("TOOLS:")
    print(json.dumps(result["tool_runs"], indent=2))
    print("FINAL:", result["answer"])


def main() -> None:
    show_local_errors()
    show_live_error()


if __name__ == "__main__":
    main()
