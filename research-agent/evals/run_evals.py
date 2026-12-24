"""Run the research eval questions against the live pipeline."""

from __future__ import annotations

import json
from pathlib import Path

from research_agent.agents.pipeline import run_research

QUESTIONS = Path(__file__).with_name("questions.json")


def main() -> None:
    cases = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    passed = 0
    for case in cases:
        result = run_research(case["question"])
        sources = result.get("sources") or []
        report = result.get("report") or ""
        source_ok = len(sources) >= case["expect_min_sources"]
        needle = case.get("expect_answer_contains")
        answer_ok = True if not needle else needle.lower() in report.lower()
        ok = source_ok and answer_ok
        passed += int(ok)
        print(("PASS" if ok else "FAIL"), case["question"])
        print("  sources:", len(sources))
    print(f"{passed}/{len(cases)} passed")
    if passed != len(cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
