"""Stage 3 check: run three requests through the checkpointed supervisor graph."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Let the script import supervisor_workflow from src/.
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.graph import run_request
from supervisor_workflow.models.roles import TEAM

# One request for each specialist.
REQUESTS = [
    "I was charged twice on my invoice.",
    "I cannot login, the page keeps looping.",
    "How much does the Team plan cost?",
]


def main() -> None:
    print("=== Stage 3: supervisor graph with Postgres checkpoints ===\n")
    for agent in TEAM:
        print(agent.name.upper())
        print(f"  role: {agent.role}")
        print(f"  goal: {agent.goal}")
        print(f"  tools: {', '.join(agent.tools) or 'none'}")
        print(f"  output: {agent.output_format}")
        print()

    for request in REQUESTS:
        result = run_request(request, approval="yes")
        print("REQUEST:", request)
        print("PATH:", " -> ".join(result.get("path") or []))
        print("ROUTE:", result.get("next_agent"), "|", result.get("route_reason"))
        print("ANSWER:", result.get("answer"))
        print()


if __name__ == "__main__":
    main()
