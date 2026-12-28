"""Stage 4 check: stop after billing, then resume from the checkpoint."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.graph import (
    load_checkpoint,
    next_nodes,
    resume_request,
    run_request,
)

THREAD_ID = "stage4-billing-1"
REQUEST = "I was charged twice on my invoice."


def main() -> None:
    print("=== Stage 4: crash and resume ===\n")

    stopped = run_request(
        REQUEST,
        thread_id=THREAD_ID,
        interrupt_after=["billing"],
        approval="yes",
    )
    saved = load_checkpoint(THREAD_ID)

    print("STOPPED PATH:", " -> ".join(stopped.get("path") or []))
    print("STOPPED NEXT:", next_nodes(THREAD_ID))
    print("SAVED PATH:", " -> ".join(saved.get("path") or []))
    print()

    resumed = resume_request(THREAD_ID)
    print("RESUMED PATH:", " -> ".join(resumed.get("path") or []))
    print("RESUMED NEXT:", next_nodes(THREAD_ID))
    print("ANSWER:", resumed.get("answer"))


if __name__ == "__main__":
    main()
