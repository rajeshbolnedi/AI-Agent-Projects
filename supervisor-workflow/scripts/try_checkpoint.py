"""Stage 3 check: run one request and read the saved Postgres checkpoint."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.graph import load_checkpoint, run_request

THREAD_ID = "stage3-billing-1"
REQUEST = "I was charged twice on my invoice."


def main() -> None:
    print("=== Stage 3: Postgres checkpoints ===\n")
    result = run_request(REQUEST, thread_id=THREAD_ID, approval="yes")
    saved = load_checkpoint(THREAD_ID)

    print("THREAD:", THREAD_ID)
    print("REQUEST:", REQUEST)
    print("PATH:", " -> ".join(result.get("path") or []))
    print("ANSWER:", result.get("answer"))
    print()
    print("SAVED PATH:", " -> ".join(saved.get("path") or []))
    print("SAVED ANSWER:", saved.get("answer"))
    print("SAVED NEXT:", saved.get("next_agent"))


if __name__ == "__main__":
    main()
