"""Step 4 check: run one tool, send the result back, then read the final answer.

This is one round trip, not the 5-step loop. The loop comes in Step 5.
"""

from __future__ import annotations

import json
import sys
from typing import Any

from pydantic import ValidationError

from tool_calling_assistant.config import get_settings
from tool_calling_assistant.llm.inference_engine import chat_messages
from tool_calling_assistant.prompts import SYSTEM_PROMPT
from tool_calling_assistant.guardrails.arguments import format_validation_error
from tool_calling_assistant.tools.registry import (
    list_tool_schemas,
    run_tool,
)


def assistant_tool_message(result: dict[str, Any], provider: str) -> dict[str, Any]:
    tool_calls = []
    for call in result["tool_calls"]:
        arguments = call["arguments"]
        # Groq expects tool arguments as a JSON string when we send them back.
        if provider == "groq":
            arguments = json.dumps(arguments)
        tool_calls.append(
            {
                "id": call["id"],
                "type": "function",
                "function": {"name": call["name"], "arguments": arguments},
            }
        )
    return {
        "role": "assistant",
        "content": result["content"] or None,
        "tool_calls": tool_calls,
    }


def main() -> None:
    prompt = " ".join(sys.argv[1:]) or "What is 12 * 7?"
    tools = list_tool_schemas()
    settings = get_settings()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": prompt},
    ]

    print("USER:", prompt)
    first = chat_messages(messages, tools, settings)
    print("PROVIDER:", first["provider"], first["model"])

    # No tool call: the model already answered with text. Stop here.
    if not first["tool_calls"]:
        print("MODEL DECISION: answer directly")
        print("FINAL:", first["content"])
        return

    print("MODEL DECISION: call a tool")
    print(json.dumps(first["tool_calls"], indent=2))
    messages.append(assistant_tool_message(first, first["provider"]))

    # One round trip: run each requested tool, then send the results back.
    for call in first["tool_calls"]:
        print(f"\nRUNNING {call['name']} with {call['arguments']}")
        try:
            output = run_tool(call["name"], call["arguments"])
        except ValidationError as exc:
            # Step 6 will send this error back to the model. Step 4 stops here.
            print("VALIDATION FAILED:", format_validation_error(exc))
            return
        except Exception as exc:  # noqa: BLE001 - show the tool error and stop
            print("TOOL FAILED:", exc)
            return

        print("TOOL RESULT:", output)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call["id"],
                "name": call["name"],
                "content": output,
            }
        )

    print("\nSENDING TOOL RESULTS BACK TO THE MODEL")
    second = chat_messages(messages, tools, settings)

    if second["tool_calls"]:
        print("MODEL ASKED FOR ANOTHER TOOL:")
        print(json.dumps(second["tool_calls"], indent=2))
        print("Step 4 stops after one round trip. Step 5 will keep looping.")
        return

    print("FINAL:", second["content"])


if __name__ == "__main__":
    main()
