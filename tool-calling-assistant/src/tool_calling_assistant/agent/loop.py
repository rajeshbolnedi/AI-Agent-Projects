"""Step 5: keep talking to the model until a final answer, or 5 steps.

Each step:
1. send the conversation and tool list to the model
2. if tool_calls is empty, the model answered with text -> stop
3. if the model asked for tools, validate, run, and send results back
4. repeat, but never more than max_steps
"""

from __future__ import annotations

import json
from typing import Any

from pydantic import ValidationError

from tool_calling_assistant.config import Settings, get_settings
from tool_calling_assistant.llm.client import SYSTEM_PROMPT, chat_messages
from tool_calling_assistant.tools.registry import (
    format_validation_error,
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


def run_agent(
    user_message: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    tools = list_tool_schemas()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]
    tool_runs: list[dict[str, Any]] = []

    # The step limit is the safety rail. Without it, a confused model
    # could keep requesting tools forever.
    for step in range(1, settings.max_steps + 1):
        response = chat_messages(messages, tools, settings)

        # Empty tool_calls means the model answered with text. Stop.
        if not response["tool_calls"]:
            return {
                "answer": response["content"] or "I could not produce an answer.",
                "steps": step,
                "stopped_reason": "final_answer",
                "tool_runs": tool_runs,
                "provider": response["provider"],
                "model": response["model"],
            }

        messages.append(assistant_tool_message(response, response["provider"]))

        for call in response["tool_calls"]:
            try:
                output = run_tool(call["name"], call["arguments"])
                ok = True
                error = None
            except ValidationError as exc:
                # Step 6 will send this error back to the model.
                output = format_validation_error(exc)
                ok = False
                error = output
            except Exception as exc:  # noqa: BLE001 - keep the loop readable
                output = f"Tool {call['name']} failed: {exc}"
                ok = False
                error = output

            tool_runs.append(
                {
                    "step": step,
                    "tool_name": call["name"],
                    "arguments": call["arguments"],
                    "output": output,
                    "ok": ok,
                    "error": error,
                }
            )

            if not ok:
                return {
                    "answer": output,
                    "steps": step,
                    "stopped_reason": "error",
                    "tool_runs": tool_runs,
                    "provider": response["provider"],
                    "model": response["model"],
                }

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": call["name"],
                    "content": output,
                }
            )

    return {
        "answer": (
            "I reached the step limit before finishing. "
            "Please ask a simpler question or try again."
        ),
        "steps": settings.max_steps,
        "stopped_reason": "max_steps",
        "tool_runs": tool_runs,
        "provider": settings.llm_provider,
        "model": settings.active_model,
    }
