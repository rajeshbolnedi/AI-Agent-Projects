"""Calendar tool. Reads local events from data/calendar.json."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator


class CalendarArgs(BaseModel):
    """Pydantic checks calendar arguments before the tool is allowed to run."""

    date: str | None = Field(
        default=None,
        description="Date in YYYY-MM-DD. Defaults to today if omitted.",
    )

    @field_validator("date")
    @classmethod
    def validate_optional_date(cls, value: str | None) -> str | None:
        if value is None or str(value).strip() == "":
            return None
        cleaned = str(value).strip()
        date.fromisoformat(cleaned)
        return cleaned

PROJECT_ROOT = Path(__file__).resolve().parents[3]
CALENDAR_PATH = PROJECT_ROOT / "data" / "calendar.json"


def run_calendar(arguments: dict[str, Any]) -> str:
    raw = arguments.get("date")
    raw_date = str(raw).strip() if raw else ""
    day = date.fromisoformat(raw_date) if raw_date else date.today()

    payload = json.loads(CALENDAR_PATH.read_text(encoding="utf-8"))
    matches = [event for event in payload.get("events", []) if event["date"] == day.isoformat()]

    if not matches:
        return f"No events found on {day.isoformat()}."

    lines = [f"Events on {day.isoformat()}:"]
    for event in matches:
        lines.append(
            f"- {event['start']}-{event['end']}: {event['title']} ({event['location']})"
        )
    return "\n".join(lines)


CALENDAR_TOOL: dict[str, Any] = {
    "name": "list_calendar_events",
    "description": (
        "List calendar events for one date. Use this when the user asks "
        "what is on their schedule. Dates must be YYYY-MM-DD."
    ),
    "parameters": {
        "type": "object",
        "properties": {
            "date": {
                "type": "string",
                "description": "Date in YYYY-MM-DD. Defaults to today if omitted.",
            }
        },
        "required": [],
    },
    "args_model": CalendarArgs,
    "handler": run_calendar,
}
