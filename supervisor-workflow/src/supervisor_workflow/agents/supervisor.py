"""Stage 2 supervisor.

The first visit asks Groq for a structured RouteDecision.
The second visit finishes after a specialist has answered.
Stage 6 stops the run if the step cap or cost cap is already reached.
"""

from __future__ import annotations

import json

from supervisor_workflow.guardrails.caps import add_usage, cap_reason, stop_for_cap
from supervisor_workflow.llm.client import ModelCallError, ModelReply, ask_reply
from supervisor_workflow.prompts import load_prompt
from supervisor_workflow.models.schemas import RouteDecision
from supervisor_workflow.models.state import WorkflowState


def supervisor_node(state: WorkflowState) -> dict:
    # Stop before more work if this run already hit a cap.
    reason = cap_reason(state)
    if reason:
        return stop_for_cap(state, reason)

    # Copy the path, then record that the supervisor ran.
    path = list(state.get("path") or [])
    path.append("supervisor")

    results = list(state.get("specialist_results") or [])
    if results:
        # A specialist already answered, so this visit finishes the run.
        last = results[-1]
        decision = RouteDecision(
            next_agent="FINISH",
            reason="A specialist already answered, so the run can finish.",
        )
        return {
            "path": path,
            "next_agent": decision.next_agent,
            "route_reason": decision.reason,
            "answer": last.get("summary", ""),
        }

    # First visit: ask the model, then let the graph route from next_agent.
    decision, reply = route_request(state.get("request", ""))
    update = {
        "path": path,
        "next_agent": decision.next_agent,
        "route_reason": decision.reason,
    }
    if reply is not None:
        update.update(add_usage(state, reply.input_tokens, reply.output_tokens))
        # The call already happened. If it crossed the cost cap, do not route on.
        crossed = cap_reason({**state, **update})
        if crossed:
            stopped = stop_for_cap({**state, **update}, crossed)
            stopped.update(
                {
                    "path": path,
                    "input_tokens": update["input_tokens"],
                    "output_tokens": update["output_tokens"],
                    "cost_usd": update["cost_usd"],
                }
            )
            return stopped
    return update


def choose_specialist(request: str) -> RouteDecision:
    decision, _reply = route_request(request)
    return decision


def route_request(request: str) -> tuple[RouteDecision, ModelReply | None]:
    system_prompt = load_prompt("route_prompt.txt")
    try:
        reply = ask_reply(system_prompt, request)
        return parse_route_decision(reply.text), reply
    except (ModelCallError, ValueError):
        # All retries failed, or the reply was not a valid RouteDecision.
        fallback = RouteDecision(
            next_agent="technical",
            reason="Routing failed, so technical takes the request.",
        )
        return fallback, None


def parse_route_decision(text: str) -> RouteDecision:
    # Keep the JSON object even if the model wraps it in extra text.
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        raise ValueError(f"Supervisor reply is not JSON: {text}")

    data = json.loads(text[start : end + 1])
    decision = RouteDecision.model_validate(data)
    if decision.next_agent == "FINISH":
        raise ValueError("The first supervisor visit must choose a specialist.")
    if not decision.reason.strip():
        raise ValueError("RouteDecision.reason must not be empty.")
    return decision
