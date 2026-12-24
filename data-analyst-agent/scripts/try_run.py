"""Step 3 check: Groq writes Python or SQL, then the sandbox runs it.

The question has a known answer:
total revenue by region
East 10450, North 10050, South 10870, West 14330
"""

from __future__ import annotations

import sys
from pathlib import Path

from data_analyst_agent.agents.code_writer import CodeWriteError, write_analysis_code
from data_analyst_agent.data.load import DataLoadError
from data_analyst_agent.llm.client import ModelCallError
from data_analyst_agent.sandbox.runner import CodeRunError, run_analysis_code

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = [
    PROJECT_ROOT / "data" / "sample_sales.csv",
    PROJECT_ROOT / "data" / "sample_sales.sqlite",
]
QUESTION = "What is total revenue by region?"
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
    written = write_analysis_code(path, QUESTION)
    print("LANGUAGE:", written["language"])
    print("CODE:")
    print(written["code"])
    result = run_analysis_code(path, written["language"], written["code"])
    print("RESULT:")
    for row in result["rows"]:
        print(" ", row)
    found = region_totals(result)
    print("PARSED TOTALS:", found)
    if found != EXPECTED:
        raise SystemExit(f"Unexpected totals for {path.name}: {found}")
    print("Known-answer check: passed")
    print()


def main() -> None:
    sources = [Path(item) for item in sys.argv[1:]] or DEFAULT_SOURCES
    try:
        for path in sources:
            show(path)
    except (DataLoadError, ModelCallError, CodeWriteError, CodeRunError, ValueError) as exc:
        print(f"Step 3 failed: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
