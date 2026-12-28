"""Stage 2 supervisor.

The first visit asks Groq for a structured RouteDecision.
The second visit finishes after a specialist has answered.
"""

from __future__ import annotations

import json

from supervisor_workflow.llm.client import ModelCallError, ask_text
from supervisor_workflow.prompts import load_prompt
from supervisor_workflow.schemas import RouteDecision
from supervisor_workflow.state import WorkflowState


def supervisor_node(state: WorkflowState) -> dict:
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
    decision = choose_specialist(state.get("request", ""))
    return {
        "path": path,
        "next_agent": decision.next_agent,
        "route_reason": decision.reason,
    }


def choose_specialist(request: str) -> RouteDecision:
    system_prompt = load_prompt("route_prompt.txt")
    try:
        raw = ask_text(system_prompt, request)
        return parse_route_decision(raw)
    except (ModelCallError, ValueError):
        # All retries failed, or the reply was not a valid RouteDecision.
        return RouteDecision(
            next_agent="technical",
            reason="Routing failed, so technical takes the request.",
        )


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
