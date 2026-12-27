"""Stage 2 check: ask the supervisor to route three requests."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.supervisor import choose_specialist

REQUESTS = [
    "I was charged twice on my invoice.",
    "I cannot login, the page keeps looping.",
    "How much does the Team plan cost?",
]


def main() -> None:
    print("=== Stage 2: structured routing ===\n")
    for request in REQUESTS:
        decision = choose_specialist(request)
        print("REQUEST:", request)
        print("NEXT:", decision.next_agent)
        print("REASON:", decision.reason)
        print()


if __name__ == "__main__":
    main()