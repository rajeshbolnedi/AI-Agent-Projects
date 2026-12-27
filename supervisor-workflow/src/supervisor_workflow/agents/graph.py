"""Build the supervisor graph.

START goes to the supervisor.
The supervisor chooses billing, technical, sales, or FINISH.
Stage 2 asks Groq for that choice.
Each specialist returns to the supervisor.
"""

from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from supervisor_workflow.agents.billing import billing_node
from supervisor_workflow.agents.sales import sales_node
from supervisor_workflow.agents.supervisor import supervisor_node
from supervisor_workflow.agents.technical import technical_node
from supervisor_workflow.state import WorkflowState


def route_next(state: WorkflowState) -> str:
    # The supervisor writes next_agent. This function only reads that choice.
    # Return FINISH, not END. The map below turns FINISH into END.
    return state.get("next_agent") or "FINISH"


def build_graph():
    builder = StateGraph(WorkflowState)
    # Node names must match the routing map below.
    builder.add_node("supervisor", supervisor_node)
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
            "billing": "billing",
            "technical": "technical",
            "sales": "sales",
            "FINISH": END,
        },
    )
    # Each specialist returns to the supervisor so it can finish the run.
    builder.add_edge("billing", "supervisor")
    builder.add_edge("technical", "supervisor")
    builder.add_edge("sales", "supervisor")
    # compile() checks the edges and builds a graph that invoke() can run.
    return builder.compile()


def run_request(request: str, customer_id: str = "C-100") -> WorkflowState:
    graph = build_graph()
    # Start with an empty path. Each node appends its own name.
    return graph.invoke(
        {
            "request": request,
            "customer_id": customer_id,
            "path": [],
            "specialist_results": [],
        }
    )
