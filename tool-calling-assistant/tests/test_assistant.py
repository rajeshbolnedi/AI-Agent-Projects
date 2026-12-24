"""Offline checks for tools, guardrails, and reply parsing."""

from __future__ import annotations

import unittest

from tool_calling_assistant.guardrails.arguments import validate_tool_arguments
from tool_calling_assistant.llm.response_parser import read_model_message
from tool_calling_assistant.prompts import SYSTEM_PROMPT
from tool_calling_assistant.tools.calculator import CALCULATOR_TOOL


class ToolCallingTests(unittest.TestCase):
    def test_calculator_returns_84(self) -> None:
        result = CALCULATOR_TOOL["handler"]({"expression": "12 * 7"})
        self.assertEqual(result, "84")

    def test_empty_city_is_rejected(self) -> None:
        with self.assertRaises(Exception):
            validate_tool_arguments("get_weather", {"city": "  "})

    def test_parser_reads_tool_call(self) -> None:
        parsed = read_model_message(
            {
                "content": "",
                "tool_calls": [
                    {
                        "id": "1",
                        "function": {
                            "name": "calculator",
                            "arguments": '{"expression": "12 * 7"}',
                        },
                    }
                ],
            }
        )
        self.assertEqual(parsed["tool_calls"][0]["name"], "calculator")
        self.assertEqual(parsed["tool_calls"][0]["arguments"]["expression"], "12 * 7")

    def test_system_prompt_mentions_tools(self) -> None:
        self.assertIn("calculator", SYSTEM_PROMPT)
        self.assertIn("get_weather", SYSTEM_PROMPT)


if __name__ == "__main__":
    unittest.main()
