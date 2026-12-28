"""Shared specialist helpers.

Idempotency: if this agent already wrote a result, return it again.
"""

from __future__ import annotations

from supervisor_workflow.models.state import WorkflowState


def already_answered(state: WorkflowState, agent: str) -> dict | None:
    for item in state.get("specialist_results") or []:
        if item.get("agent") == agent:
            return item
    return None


def record_result(state: WorkflowState, agent: str, result: dict) -> dict:
    path = list(state.get("path") or [])
    path.append(agent)

    existing = already_answered(state, agent)
    if existing is not None:
        # A retry or resume reached this node again. Keep the first result.
        return {
            "path": path,
            "specialist_results": list(state.get("specialist_results") or []),
        }

    results = list(state.get("specialist_results") or [])
    results.append(result)
    return {"path": path, "specialist_results": results}
