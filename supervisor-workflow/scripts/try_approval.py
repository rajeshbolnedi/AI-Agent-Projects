"""Stage 7 check: pause before billing, then approve one run and reject another."""

from __future__ import annotations

import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.graph import next_nodes, resume_request, run_request

REQUEST = "I was charged twice on my invoice."


def show(title: str, thread_id: str, result: dict) -> None:
    print(title)
    print("PATH:", " -> ".join(result.get("path") or []) or "(none)")
    print("NEXT:", next_nodes(thread_id) or "(none)")
    print("STOP:", result.get("stop_reason") or "(none)")
    print("ANSWER:", result.get("answer"))
    print()


def main() -> None:
    print("=== Stage 7: human approval ===\n")

    yes_id = f"stage7-yes-{uuid.uuid4()}"
    paused = run_request(REQUEST, thread_id=yes_id)
    show("PAUSED FOR APPROVAL", yes_id, paused)

    approved = resume_request(yes_id, approval="yes")
    show("APPROVED", yes_id, approved)

    no_id = f"stage7-no-{uuid.uuid4()}"
    run_request(REQUEST, thread_id=no_id)
    rejected = resume_request(no_id, approval="no")
    show("REJECTED", no_id, rejected)


if __name__ == "__main__":
    main()
