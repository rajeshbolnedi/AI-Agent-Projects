"""Step 3 check: validate tool arguments with Pydantic.

This does not run any tool. It only accepts or rejects the arguments.
"""

from __future__ import annotations

from pydantic import ValidationError

from tool_calling_assistant.guardrails.arguments import (
    format_validation_error,
    validate_tool_arguments,
)

CASES = [
    ("calculator", {"expression": "12 * 7"}),
    ("calculator", {}),
    ("calculator", {"expression": "   "}),
    ("get_weather", {"city": "Paris"}),
    ("get_weather", {"city": "  "}),
    ("list_calendar_events", {"date": "2026-12-19"}),
    ("list_calendar_events", {}),
    ("list_calendar_events", {"date": "tomorrow"}),
    ("not_a_tool", {"expression": "1 + 1"}),
]


def main() -> None:
    print("=== Step 3: Pydantic checks arguments before a tool may run ===\n")
    for name, arguments in CASES:
        print(f"TOOL: {name}")
        print(f"ARGS: {arguments}")
        try:
            parsed = validate_tool_arguments(name, arguments)
        except ValidationError as exc:
            print("RESULT: rejected")
            print(format_validation_error(exc))
        except ValueError as exc:
            print("RESULT: rejected")
            print(exc)
        else:
            print("RESULT: accepted")
            print("PARSED:", parsed.model_dump())
        print()


if __name__ == "__main__":
    main()
