"""Stage 6 check: a normal run finishes, then step and cost caps stop a run."""

from __future__ import annotations

import sys
import uuid
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow import config
from supervisor_workflow.agents.graph import run_request

REQUEST = "I was charged twice on my invoice."
real_settings = config.get_settings


def with_caps(**changes):
    def capped_settings():
        return replace(real_settings(), **changes)

    return capped_settings


def show(title: str, result: dict) -> None:
    print(title)
    print("PATH:", " -> ".join(result.get("path") or []) or "(none)")
    print("STOP:", result.get("stop_reason") or "(none)")
    print("COST:", result.get("cost_usd"))
    print("ANSWER:", result.get("answer"))
    print()


def main() -> None:
    print("=== Stage 6: step and cost caps ===\n")

    normal = run_request(REQUEST, thread_id=f"stage6-normal-{uuid.uuid4()}", approval="yes")
    show("NORMAL RUN", normal)

    config.get_settings = with_caps(max_steps=0)
    try:
        stepped = run_request(REQUEST, thread_id=f"stage6-steps-{uuid.uuid4()}")
    finally:
        config.get_settings = real_settings
    show("STEP CAP", stepped)

    config.get_settings = with_caps(max_cost_usd=0.0)
    try:
        costly = run_request(REQUEST, thread_id=f"stage6-cost-{uuid.uuid4()}")
    finally:
        config.get_settings = real_settings
    show("COST CAP", costly)


if __name__ == "__main__":
    main()
