"""Step 5 check: run the known question, then make a chart and a 3-line summary."""

from __future__ import annotations

import sys
from pathlib import Path

from data_analyst_agent.agents.analyze import analyze_question
from data_analyst_agent.agents.code_writer import CodeWriteError
from data_analyst_agent.agents.loop import RetryLimitError
from data_analyst_agent.charts.plot import ChartError
from data_analyst_agent.data.load import DataLoadError
from data_analyst_agent.llm.client import ModelCallError
from data_analyst_agent.sandbox.runner import CodeRunError
from data_analyst_agent.writing.summary import SummaryError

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
    outcome = analyze_question(path, QUESTION, chart_name=path.name.replace(".", "-"))
    print("LANGUAGE:", outcome["language"])
    print("CODE:")
    print(outcome["code"])
    print("RESULT:")
    for row in outcome["result"]["rows"]:
        print(" ", row)
    found = region_totals(outcome["result"])
    if found != EXPECTED:
        raise SystemExit(f"Unexpected totals for {path.name}: {found}")
    chart_path = Path(outcome["chart_path"])
    if not chart_path.exists():
        raise SystemExit(f"Chart file was not written: {chart_path}")
    html = chart_path.read_text(encoding="utf-8")
    if "plotly" not in html.lower():
        raise SystemExit("Chart file does not look like a Plotly chart.")
    print("CHART:", chart_path)
    print("SUMMARY:")
    for index, line in enumerate(outcome["summary"], start=1):
        print(f"  {index}. {line}")
    if len(outcome["summary"]) != 3:
        raise SystemExit("Summary must have exactly 3 lines.")
    summary_text = " ".join(outcome["summary"])
    if "West" not in summary_text and "14330" not in summary_text:
        raise SystemExit("Summary should mention the highest region or its revenue.")
    print("Chart and summary check: passed")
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
        ChartError,
        SummaryError,
        ValueError,
    ) as exc:
        print(f"Step 5 failed: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
