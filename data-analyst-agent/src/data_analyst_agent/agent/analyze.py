"""Step 5: after a successful run, add a chart and a 3-line summary."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from data_analyst_agent.agent.loop import run_with_retries
from data_analyst_agent.charts.plot import build_chart, save_chart_html
from data_analyst_agent.config import PROJECT_ROOT
from data_analyst_agent.writing.summary import write_summary


def analyze_question(
    path: str | Path,
    question: str,
    chart_name: str | None = None,
) -> dict[str, Any]:
    """Run the question, then create a chart and a 3-line summary."""
    outcome = run_with_retries(path, question)
    figure = build_chart(outcome["result"], title=question)
    file_stem = chart_name or Path(path).name.replace(".", "-")
    chart_path = save_chart_html(
        figure,
        PROJECT_ROOT / "output" / f"{file_stem}-chart.html",
    )
    summary = write_summary(question, outcome["result"])
    outcome["chart_path"] = str(chart_path)
    outcome["summary"] = summary
    return outcome
