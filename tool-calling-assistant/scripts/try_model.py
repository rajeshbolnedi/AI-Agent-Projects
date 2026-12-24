"""Step 2 check: send a message and the tool list to the model.

This does not run any tool. It only prints what the model asked for.
"""

from __future__ import annotations

import json
import sys

from tool_calling_assistant.llm.inference_engine import ask_model
from tool_calling_assistant.tools.registry import list_tool_schemas


def show(prompt: str) -> None:
    print("=" * 60)
    print("USER:", prompt)
    result = ask_model(prompt, list_tool_schemas())
    print("PROVIDER:", result["provider"], result["model"])

    # This is where we read the model's choice.
    # tool_calls present  -> the model asked our code to run a tool
    # tool_calls empty    -> the model answered with text
    # Step 2 only prints that choice. try_round_trip.py runs the tool in Step 4.
    if result["tool_calls"]:
        print("MODEL DECISION: call a tool")
        print(json.dumps(result["tool_calls"], indent=2))
    else:
        print("MODEL DECISION: answer directly")
        print(result["content"])

    print("\nRAW MODEL MESSAGE:")
    print(json.dumps(result["raw_message"], indent=2))


def main() -> None:
    prompts = sys.argv[1:] or [
        "What is 12 * 7?",
        "Hello! How are you?",
    ]
    for prompt in prompts:
        show(prompt)
        print()


if __name__ == "__main__":
    main()
