"""Stage 8 check: route 30 labeled requests and print the score."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.supervisor import choose_specialist

EVAL_FILE = ROOT / "data" / "routing_eval.json"
# Groq on-demand allows about 10 routing calls per minute.
PAUSE_SECONDS = 6.5
FALLBACK_REASON = "Routing failed, so technical takes the request."


def route_one(request: str):
    decision = choose_specialist(request)
    # A 429 can exhaust the short Stage 5 retries. Wait and try that case again.
    if decision.reason == FALLBACK_REASON:
        time.sleep(PAUSE_SECONDS)
        decision = choose_specialist(request)
    return decision


def main() -> None:
    print("=== Stage 8: 30-request routing eval ===\n")
    cases = json.loads(EVAL_FILE.read_text(encoding="utf-8"))
    correct = 0

    for index, case in enumerate(cases, start=1):
        if index > 1:
            time.sleep(PAUSE_SECONDS)
        decision = route_one(case["request"])
        matched = decision.next_agent == case["expected"]
        if matched:
            correct += 1
        mark = "OK" if matched else "MISS"
        print(f"{index:02d} {mark} expected={case['expected']} got={decision.next_agent}")
        print(f"   {case['request']}")
        if not matched:
            print(f"   reason: {decision.reason}")

    total = len(cases)
    print()
    print("SCORE:", f"{correct}/{total}")
    print("ACCURACY:", f"{(correct / total) * 100:.0f}%")


if __name__ == "__main__":
    main()
