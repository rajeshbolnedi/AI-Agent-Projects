"""Start, read, and approve one workflow run.

Stage 9 uses this from the FastAPI routes.
Redis is checked first. Postgres is used when the cache is empty.
"""

from __future__ import annotations

import uuid

from supervisor_workflow.agents.graph import (
    load_checkpoint,
    next_nodes,
    resume_request,
    run_request,
)
from supervisor_workflow.models.state import WorkflowState
from supervisor_workflow.storage.cache import get_run, set_run


def public_view(thread_id: str, state: WorkflowState, source: str) -> dict:
    waiting = next_nodes(thread_id)
    status = "finished"
    if waiting:
        status = "waiting_for_approval" if "approval" in waiting else "paused"
    elif state.get("stop_reason"):
        status = "stopped"

    return {
        "thread_id": thread_id,
        "status": status,
        "path": list(state.get("path") or []),
        "next_agent": state.get("next_agent"),
        "answer": state.get("answer"),
        "stop_reason": state.get("stop_reason") or "",
        "next": list(waiting),
        "source": source,
    }


def start_run(request: str, customer_id: str = "C-100") -> dict:
    thread_id = str(uuid.uuid4())
    state = run_request(request, customer_id=customer_id, thread_id=thread_id)
    view = public_view(thread_id, state, "live")
    set_run(thread_id, view)
    return view


def read_run(thread_id: str) -> dict:
    cached = get_run(thread_id)
    if cached is not None:
        cached["source"] = "redis"
        return cached

    state = load_checkpoint(thread_id)
    if not state:
        raise KeyError(thread_id)
    view = public_view(thread_id, state, "postgres")
    set_run(thread_id, view)
    return view


def approve_run(thread_id: str, decision: str) -> dict:
    state = resume_request(thread_id, approval=decision)
    view = public_view(thread_id, state, "live")
    set_run(thread_id, view)
    return view
