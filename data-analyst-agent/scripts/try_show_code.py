"""Step 7 check: the analysis result includes the code that actually ran."""

from __future__ import annotations

from pathlib import Path

from data_analyst_agent.agents.analyze import analyze_question

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "sample_sales.csv"
QUESTION = "What is total revenue by region?"


def main() -> None:
    outcome = analyze_question(CSV_PATH, QUESTION, chart_name="step7-csv")
    print("QUESTION:", QUESTION)
    print("LANGUAGE:", outcome["ran_language"])
    print("CODE THAT RAN:")
    print(outcome["ran_code"])
    print("SUMMARY:")
    for line in outcome["summary"]:
        print(" ", line)
    last = outcome["attempts"][-1]
    if last["error"]:
        raise SystemExit("The last attempt should be the successful run.")
    if outcome["ran_code"] != last["code"]:
        raise SystemExit("ran_code does not match the successful attempt.")
    if not outcome["ran_code"].strip():
        raise SystemExit("ran_code is empty.")
    print("Show-code check: passed")


if __name__ == "__main__":
    main()
