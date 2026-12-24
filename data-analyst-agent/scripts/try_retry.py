"""Step 4 check: start from broken SQL, send the error back, and retry.

The first snippet uses a fake column, sales_amount.
The real column is revenue.
Groq should repair the code. The known totals must still match.
"""

from __future__ import annotations

import sys
from pathlib import Path

from data_analyst_agent.agents.code_writer import CodeWriteError
from data_analyst_agent.agents.loop import RetryLimitError, run_with_retries
from data_analyst_agent.data.load import DataLoadError
from data_analyst_agent.llm.client import ModelCallError
from data_analyst_agent.sandbox.runner import CodeRunError

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = [
    PROJECT_ROOT / "data" / "sample_sales.csv",
    PROJECT_ROOT / "data" / "sample_sales.sqlite",
]
QUESTION = "What is total revenue by region?"
BROKEN_SQL = (
    "SELECT region, SUM(sales_amount) AS total_revenue FROM sales GROUP BY region"
)
EXPECTED = {
    "East": 10450,
    "North": 10050,
    "South": 10870,
    "West": 14330,
}


def region_totals(result: dict) -> dict[str, int]:
    totals: dict[str, int] = {}
    for row in result["rows"]:
        region = None
        revenue = None
        for key, value in row.items():
            lowered = str(key).lower()
            if lowered == "region":
                region = str(value)
            if lowered in {"revenue", "total_revenue", "sum_revenue", "value"}:
                revenue = value
        if region is None or revenue is None:
            values = list(row.values())
            if len(values) >= 2:
                region = str(values[0])
                revenue = values[1]
        if region in EXPECTED and revenue is not None:
            totals[region] = int(revenue)
    return totals


def show(path: Path) -> None:
    print("=" * 60)
    print("FILE:", path)
    print("QUESTION:", QUESTION)
    print("FIRST CODE (broken on purpose):")
    print(BROKEN_SQL)
    outcome = run_with_retries(
        path,
        QUESTION,
        initial_language="sql",
        initial_code=BROKEN_SQL,
    )
    for attempt in outcome["attempts"]:
        print(f"\nATTEMPT {attempt['attempt']} ({attempt['language']}):")
        print(attempt["code"])
        if attempt["error"]:
            print("ERROR:", attempt["error"])
        else:
            print("RESULT:")
            for row in attempt["result"]["rows"]:
                print(" ", row)
    print("RETRIES USED:", outcome["retries_used"])
    found = region_totals(outcome["result"])
    print("PARSED TOTALS:", found)
    if outcome["retries_used"] < 1:
        raise SystemExit("Expected at least one retry after the broken first code.")
    if found != EXPECTED:
        raise SystemExit(f"Unexpected totals for {path.name}: {found}")
    print("Retry check: passed")
    print()


def main() -> None:
    sources = [Path(item) for item in sys.argv[1:]] or DEFAULT_SOURCES
    try:
        for path in sources:
            show(path)
    except (
        DataLoadError,
        ModelCallError,
        CodeWriteError,
        CodeRunError,
        RetryLimitError,
        ValueError,
    ) as exc:
        print(f"Step 4 failed: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
