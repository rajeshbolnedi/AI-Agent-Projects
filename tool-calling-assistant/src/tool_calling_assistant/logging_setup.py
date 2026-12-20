"""Write one JSON line per agent event to logs/agent.jsonl."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from tool_calling_assistant.config import PROJECT_ROOT

LOG_DIR = PROJECT_ROOT / "logs"
LOG_PATH = LOG_DIR / "agent.jsonl"


def new_request_id() -> str:
    return uuid4().hex[:12]


def clip(value: Any, limit: int = 500) -> str:
    text = str(value)
    if len(text) <= limit:
        return text
    return text[:limit] + "..."


def log_event(event: str, **fields: Any) -> None:
    """Append a log record. Never write API keys or raw provider headers."""
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **fields,
    }
    with LOG_PATH.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, default=str) + "\n")
