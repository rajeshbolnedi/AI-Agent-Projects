"""Stage 8 check: print the supervisor graph and the path of one request."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.graph import run_request
from supervisor_workflow.api.visualize import graph_mermaid, path_text

REQUEST = "I was charged twice on my invoice."


def main() -> None:
    print("=== Stage 8: graph visualization ===\n")
    print("GRAPH:")
    print(graph_mermaid())
    print()

    result = run_request(REQUEST, approval="yes")
    print("REQUEST:", REQUEST)
    print("PATH:", path_text(result))
    print("ANSWER:", result.get("answer"))


if __name__ == "__main__":
    main()
