"""Step 5: turn a result table into a Plotly chart.

Our code chooses the chart from the result columns.
The model does not draw the chart.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


class ChartError(Exception):
    """The result table could not be turned into a chart."""


def result_frame(result: dict[str, Any]) -> pd.DataFrame:
    rows = result.get("rows") or []
    if not rows:
        raise ChartError("The result table is empty, so no chart was created.")
    return pd.DataFrame(rows)


def build_chart(result: dict[str, Any], title: str) -> go.Figure:
    """Build a bar chart when the table has a label column and a number column."""
    frame = result_frame(result)
    label_column, value_column = _chart_columns(frame)
    if label_column and value_column:
        figure = px.bar(
            frame,
            x=label_column,
            y=value_column,
            title=title,
        )
    elif value_column:
        figure = px.bar(
            frame,
            y=value_column,
            title=title,
        )
    else:
        raise ChartError("The result table has no numeric column to chart.")
    figure.update_layout(margin=dict(l=40, r=20, t=60, b=40))
    return figure


def save_chart_html(figure: go.Figure, path: str | Path) -> Path:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    figure.write_html(output, include_plotlyjs="cdn")
    return output


def _chart_columns(frame: pd.DataFrame) -> tuple[str | None, str | None]:
    numeric_columns = [
        column for column in frame.columns if pd.api.types.is_numeric_dtype(frame[column])
    ]
    label_columns = [column for column in frame.columns if column not in numeric_columns]
    label = str(label_columns[0]) if label_columns else None
    value = str(numeric_columns[0]) if numeric_columns else None
    # Prefer a revenue-like number when several numeric columns exist.
    for column in numeric_columns:
        lowered = str(column).lower()
        if any(token in lowered for token in ("revenue", "total", "sum", "amount", "value")):
            value = str(column)
            break
    return label, value
