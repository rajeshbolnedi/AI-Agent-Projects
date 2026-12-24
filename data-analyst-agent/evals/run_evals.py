"""Run the data-analyst eval questions against the live agent."""

from __future__ import annotations

import json
from pathlib import Path

from data_analyst_agent.agents.analyze import analyze_question

ROOT = Path(__file__).resolve().parents[1]
QUESTIONS = Path(__file__).with_name("questions.json")


def main() -> None:
    cases = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    passed = 0
    for case in cases:
        result = analyze_question(ROOT / case["file"], case["question"])
        rows = (result.get("result") or {}).get("rows") or []
        summary = " ".join(result.get("summary") or [])
        needle = case.get("expect_answer_contains")
        answer_ok = True if not needle else needle in summary or needle in str(rows)
        count_ok = len(rows) == case["expect_row_count"]
        ok = answer_ok and count_ok
        passed += int(ok)
        print(("PASS" if ok else "FAIL"), case["question"])
        print("  rows:", rows)
        print("  summary:", summary)
    print(f"{passed}/{len(cases)} passed")
    if passed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
