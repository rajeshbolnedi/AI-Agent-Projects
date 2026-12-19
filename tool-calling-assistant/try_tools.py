"""Step 1 check: run each tool by hand. No model is involved."""

from __future__ import annotations

import json

from tool_calling_assistant.tools.registry import TOOLS, list_tool_schemas


def main() -> None:
    print("=== Tool schemas the model will later see ===")
    print(json.dumps(list_tool_schemas(), indent=2))

    print("\n=== Run tools directly ===")
    print("calculator:", TOOLS["calculator"]["handler"]({"expression": "12 * 7"}))
    print("calendar:", TOOLS["list_calendar_events"]["handler"]({"date": "2026-12-19"}))
    print("weather:", TOOLS["get_weather"]["handler"]({"city": "Paris"}))


if __name__ == "__main__":
    main()
