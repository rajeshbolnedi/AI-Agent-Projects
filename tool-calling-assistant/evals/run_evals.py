"""Run the tool-calling eval questions against the live agent."""

from __future__ import annotations

import json
from pathlib import Path

from tool_calling_assistant.agents.loop import run_agent

QUESTIONS = Path(__file__).with_name("questions.json")


def main() -> None:
    cases = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    passed = 0
    for case in cases:
        result = run_agent(case["question"])
        tools = [item["tool_name"] for item in result["tool_runs"]]
        expected_tool = case["expect_tool"]
        tool_ok = (expected_tool in tools) if expected_tool else not tools
        needle = case.get("expect_answer_contains")
        answer_ok = True if not needle else needle.lower() in result["answer"].lower()
        ok = tool_ok and answer_ok
        passed += int(ok)
        print(("PASS" if ok else "FAIL"), case["question"])
        print("  tools:", tools or "none")
        print("  answer:", result["answer"])
    print(f"{passed}/{len(cases)} passed")
    if passed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
