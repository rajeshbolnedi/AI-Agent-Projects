"""Stop a run that takes too many steps or spends too much.

Stage 6 checks these limits before a node does more work.
"""

from __future__ import annotations

from supervisor_workflow import config
from supervisor_workflow.models.state import WorkflowState

STEP_CAP_REASON = "Stopped: step cap reached."
COST_CAP_REASON = "Stopped: cost cap reached."


def step_count(state: WorkflowState) -> int:
    return len(state.get("path") or [])


def current_cost(state: WorkflowState) -> float:
    return float(state.get("cost_usd") or 0.0)


def cap_reason(state: WorkflowState) -> str | None:
    settings = config.get_settings()
    # Path length is the number of nodes that already ran.
    if step_count(state) >= settings.max_steps:
        return STEP_CAP_REASON
    if current_cost(state) >= settings.max_cost_usd:
        return COST_CAP_REASON
    return None


def stop_for_cap(state: WorkflowState, reason: str) -> dict:
    return {
        "next_agent": "FINISH",
        "route_reason": reason,
        "answer": state.get("answer") or reason,
        "stop_reason": reason,
    }


def add_usage(state: WorkflowState, input_tokens: int, output_tokens: int) -> dict:
    settings = config.get_settings()
    old_input = int(state.get("input_tokens") or 0)
    old_output = int(state.get("output_tokens") or 0)
    new_input = old_input + input_tokens
    new_output = old_output + output_tokens
    cost = (
        new_input / 1_000_000 * settings.input_cost_per_million
        + new_output / 1_000_000 * settings.output_cost_per_million
    )
    return {
        "input_tokens": new_input,
        "output_tokens": new_output,
        "cost_usd": round(cost, 8),
    }
