"""Pause before billing and wait for a yes or no.

Stage 7 treats the billing lookup as the sensitive action.
"""

from __future__ import annotations

from langgraph.types import interrupt

from supervisor_workflow.guardrails.caps import cap_reason, stop_for_cap
from supervisor_workflow.models.state import WorkflowState

REJECT_REASON = "Stopped: billing was not approved."
YES_ANSWERS = {"yes", "y", "approve", "approved", "true"}


def approval_node(state: WorkflowState) -> dict:
    reason = cap_reason(state)
    if reason:
        return stop_for_cap(state, reason)

    # First visit pauses here. Resume returns the human answer.
    decision = interrupt(
        {
            "question": "Approve the billing lookup?",
            "request": state.get("request", ""),
        }
    )

    path = list(state.get("path") or [])
    path.append("approval")
    approved = str(decision).strip().lower() in YES_ANSWERS
    if approved:
        return {
            "path": path,
            "approved": True,
            "next_agent": "billing",
            "route_reason": "Billing was approved.",
        }

    return {
        "path": path,
        "approved": False,
        "next_agent": "FINISH",
        "route_reason": REJECT_REASON,
        "answer": REJECT_REASON,
        "stop_reason": REJECT_REASON,
    }
