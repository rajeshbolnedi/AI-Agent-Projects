"""Stage 1 supervisor.

This stub picks a specialist with keywords.
Stage 2 will replace the keywords with a structured model decision.
"""

from __future__ import annotations

from supervisor_workflow.schemas import RouteDecision
from supervisor_workflow.state import WorkflowState

# Stage 1 routing words. The first matching group wins.
BILLING_WORDS = ("invoice", "charge", "charged", "refund", "bill", "payment")
TECHNICAL_WORDS = ("login", "password", "error", "bug", "crash", "broken")
SALES_WORDS = ("price", "plan", "upgrade", "demo", "seat", "cost")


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

    # First visit: choose a specialist and let the graph route there.
    decision = choose_specialist(state.get("request", ""))
    return {
        "path": path,
        "next_agent": decision.next_agent,
        "route_reason": decision.reason,
    }


def choose_specialist(request: str) -> RouteDecision:
    text = request.lower()
    if any(word in text for word in BILLING_WORDS):
        return RouteDecision(next_agent="billing", reason="The request talks about a charge or invoice.")
    if any(word in text for word in TECHNICAL_WORDS):
        return RouteDecision(next_agent="technical", reason="The request talks about a product problem.")
    if any(word in text for word in SALES_WORDS):
        return RouteDecision(next_agent="sales", reason="The request talks about a plan or price.")
    return RouteDecision(next_agent="technical", reason="No keyword matched, so technical takes the request.")
