"""Steps 5 and 6: loop until a final answer, and send tool failures back to the model.

Each step:
1. send the conversation, including earlier chat turns, and the tool list to the model
2. if tool_calls is empty, the model answered with text -> stop
3. if the model asked for tools, validate, run, and send results back
4. if a tool fails, send a clear error message back instead of crashing
5. repeat, but never more than max_steps
"""

from __future__ import annotations

import json
from typing import Any

from tool_calling_assistant.guardrails.errors import format_tool_error, user_facing_model_error
from tool_calling_assistant.config import Settings, get_settings
from tool_calling_assistant.llm.errors import ModelCallError
from tool_calling_assistant.llm.inference_engine import chat_messages
from tool_calling_assistant.prompts import SYSTEM_PROMPT
from tool_calling_assistant.agents.logging_setup import clip, log_event, new_request_id
from tool_calling_assistant.tools.registry import list_tool_schemas, run_tool

MAX_HISTORY_MESSAGES = 12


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


def history_messages(history: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    """Keep recent user and assistant turns. Drop tool traces from the chat UI."""
    cleaned: list[dict[str, Any]] = []
    for item in history or []:
        role = item.get("role")
        content = str(item.get("content") or "").strip()
        if role in {"user", "assistant"} and content:
            cleaned.append({"role": role, "content": content})
    return cleaned[-MAX_HISTORY_MESSAGES:]


def run_agent(
    user_message: str,
    settings: Settings | None = None,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    settings = settings or get_settings()
    tools = list_tool_schemas()
    prior = history_messages(history)
    request_id = new_request_id()
    messages: list[dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        *prior,
        {"role": "user", "content": user_message},
    ]
    tool_runs: list[dict[str, Any]] = []
    log_event(
        "request_start",
        request_id=request_id,
        provider=settings.llm_provider,
        model=settings.active_model,
        history_messages=len(prior),
        user_message=clip(user_message),
    )

    # The step limit is the safety rail. Without it, a confused model
    # could keep requesting tools forever.
    for step in range(1, settings.max_steps + 1):
        try:
            response = chat_messages(messages, tools, settings)
        except Exception as exc:  # noqa: BLE001 - model/network failures should stay readable
            detail = exc.detail if isinstance(exc, ModelCallError) else str(exc)
            log_event(
                "model_error",
                request_id=request_id,
                step=step,
                detail=clip(detail),
            )
            return {
                "answer": user_facing_model_error(exc),
                "steps": step,
                "stopped_reason": "error",
                "tool_runs": tool_runs,
                "provider": settings.llm_provider,
                "model": settings.active_model,
                "request_id": request_id,
            }

        log_event(
            "model_reply",
            request_id=request_id,
            step=step,
            tool_calls=len(response["tool_calls"]),
            content=clip(response["content"]),
        )

        # Empty tool_calls means the model answered with text. Stop.
        if not response["tool_calls"]:
            answer = response["content"] or "I could not produce an answer."
            log_event(
                "request_end",
                request_id=request_id,
                steps=step,
                stopped_reason="final_answer",
                tool_runs=len(tool_runs),
                answer=clip(answer),
            )
            return {
                "answer": answer,
                "steps": step,
                "stopped_reason": "final_answer",
                "tool_runs": tool_runs,
                "provider": response["provider"],
                "model": response["model"],
                "request_id": request_id,
            }

        messages.append(assistant_tool_message(response, response["provider"]))

        for call in response["tool_calls"]:
            try:
                output = run_tool(
                    call["name"],
                    call["arguments"],
                    timeout_seconds=settings.tool_timeout_seconds,
                )
                ok = True
                error = None
            except Exception as exc:  # noqa: BLE001 - Step 6 sends failures back to the model
                output = format_tool_error(call["name"], exc)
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
            log_event(
                "tool_run",
                request_id=request_id,
                step=step,
                tool_name=call["name"],
                arguments=call["arguments"],
                ok=ok,
                output=clip(output),
            )
            # Always send the tool result back, even when it is an error.
            # The model can then explain the problem to the user.
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "name": call["name"],
                    "content": output,
                }
            )

    answer = (
        "I reached the step limit before finishing. "
        "Please ask a simpler question or try again."
    )
    log_event(
        "request_end",
        request_id=request_id,
        steps=settings.max_steps,
        stopped_reason="max_steps",
        tool_runs=len(tool_runs),
        answer=clip(answer),
    )
    return {
        "answer": answer,
        "steps": settings.max_steps,
        "stopped_reason": "max_steps",
        "tool_runs": tool_runs,
        "provider": settings.llm_provider,
        "model": settings.active_model,
        "request_id": request_id,
    }
