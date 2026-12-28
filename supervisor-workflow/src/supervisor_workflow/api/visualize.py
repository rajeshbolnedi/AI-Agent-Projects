"""Show the supervisor graph and the path one request took.

Stage 8 uses LangGraph's mermaid export for the graph picture.
"""

from __future__ import annotations

from supervisor_workflow.agents.graph import build_graph
from supervisor_workflow.models.state import WorkflowState


def graph_mermaid() -> str:
    # The picture does not need Postgres. It only reads the node and edge layout.
    return build_graph().get_graph().draw_mermaid()


def path_text(state: WorkflowState) -> str:
    path = state.get("path") or []
    if not path:
        return "(none)"
    return " -> ".join(path)
