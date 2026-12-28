"""Build the supervisor graph.

START goes to the supervisor.
The supervisor chooses billing, technical, sales, or FINISH.
Stage 2 asks Groq for that choice.
Stage 3 saves a Postgres checkpoint after each node.
Stage 4 can stop after a node and resume from that checkpoint.
Each specialist returns to the supervisor.
Stage 6 stops a run that hits the step cap or the cost cap.
Stage 7 pauses before billing until a person approves or rejects it.
"""

from __future__ import annotations

import uuid

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command

from supervisor_workflow.agents.approval import approval_node
from supervisor_workflow.agents.billing import billing_node
from supervisor_workflow.agents.sales import sales_node
from supervisor_workflow.agents.supervisor import supervisor_node
from supervisor_workflow.agents.technical import technical_node
from supervisor_workflow.models.state import WorkflowState
from supervisor_workflow.storage.checkpoints import open_checkpointer


def route_next(state: WorkflowState) -> str:
    # The supervisor writes next_agent. This function only reads that choice.
    # Return FINISH, not END. The map below turns FINISH into END.
    # Billing is sensitive, so that choice goes to approval first.
    next_agent = state.get("next_agent") or "FINISH"
    if next_agent == "billing":
        return "approval"
    return next_agent


def route_after_approval(state: WorkflowState) -> str:
    if state.get("approved"):
        return "billing"
    return "FINISH"


def build_graph(checkpointer=None, interrupt_after=None):
    builder = StateGraph(WorkflowState)
    # Node names must match the routing maps below.
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("approval", approval_node)
    builder.add_node("billing", billing_node)
    builder.add_node("technical", technical_node)
    builder.add_node("sales", sales_node)

    # Every run starts at the supervisor.
    builder.add_edge(START, "supervisor")
    # After the supervisor runs, route_next picks the next node.
    # Left side: value returned by route_next. Right side: node that runs.
    builder.add_conditional_edges(
        "supervisor",
        route_next,
        {
            "approval": "approval",
            "technical": "technical",
            "sales": "sales",
            "FINISH": END,
        },
    )
    builder.add_conditional_edges(
        "approval",
        route_after_approval,
        {
            "billing": "billing",
            "FINISH": END,
        },
    )
    # Each specialist returns to the supervisor so it can finish the run.
    builder.add_edge("billing", "supervisor")
    builder.add_edge("technical", "supervisor")
    builder.add_edge("sales", "supervisor")
    # compile() checks the edges. The checkpointer saves state after each node.
    # interrupt_after stops the run after those nodes and keeps the checkpoint.
    return builder.compile(
        checkpointer=checkpointer,
        interrupt_after=interrupt_after,
    )


def _is_waiting(result: dict) -> bool:
    return bool(result.get("__interrupt__"))


def run_request(
    request: str,
    customer_id: str = "C-100",
    thread_id: str | None = None,
    interrupt_after: list[str] | None = None,
    approval: str | None = None,
) -> WorkflowState:
    # A new thread_id starts a new run. Reusing one would continue the old checkpoint.
    thread_id = thread_id or str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer, interrupt_after=interrupt_after)
        # Start with an empty path. Each node appends its own name.
        result = graph.invoke(
            {
                "request": request,
                "customer_id": customer_id,
                "path": [],
                "specialist_results": [],
                "input_tokens": 0,
                "output_tokens": 0,
                "cost_usd": 0.0,
                "stop_reason": "",
            },
            config,
        )
        # Older checks can pass approval="yes" so a billing run still finishes.
        if approval is not None and _is_waiting(result):
            return graph.invoke(Command(resume=approval), config)
        return result


def resume_request(thread_id: str, approval: str | None = None) -> WorkflowState:
    """Continue a stopped run from the last Postgres checkpoint."""
    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        snapshot = graph.get_state(config)
        if not snapshot.values:
            raise ValueError(f"No checkpoint found for thread_id={thread_id}")
        if not snapshot.next:
            # The run already finished. Return the saved state.
            return snapshot.values
        if approval is not None:
            # Stage 7 pause: send the yes or no back into the approval node.
            return graph.invoke(Command(resume=approval), config)
        # None means: do not send a new request. Continue from the checkpoint.
        return graph.invoke(None, config)


def load_checkpoint(thread_id: str) -> WorkflowState:
    """Read the latest saved state for one thread_id."""
    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        snapshot = graph.get_state(config)
        return snapshot.values


def next_nodes(thread_id: str) -> tuple[str, ...]:
    """Show which node will run next for this thread_id."""
    config = {"configurable": {"thread_id": thread_id}}
    with open_checkpointer() as checkpointer:
        graph = build_graph(checkpointer)
        snapshot = graph.get_state(config)
        return tuple(snapshot.next or ())
