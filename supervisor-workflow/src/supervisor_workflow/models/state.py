"""Shared graph state.

Every node reads this snapshot and returns only the fields it changes.
LangGraph merges those updates into the next snapshot.
"""

from __future__ import annotations

from typing import TypedDict

from supervisor_workflow.models.schemas import AgentName


class WorkflowState(TypedDict, total=False):
    # total=False means a node may omit fields it does not change.
    request: str
    customer_id: str
    next_agent: AgentName  # read by route_next after the supervisor runs
    route_reason: str
    path: list[str]  # node names in the order they ran
    specialist_results: list[dict]
    answer: str
    retry_count: int
    input_tokens: int
    output_tokens: int
    cost_usd: float
    stop_reason: str
    approved: bool
