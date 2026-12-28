"""Retry a failing call with backoff.

Stage 5 uses this for Groq routing and specialist lookups.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import TypeVar

from supervisor_workflow.config import get_settings

T = TypeVar("T")


def call_with_retry(action: Callable[[], T], retry_on: tuple[type[BaseException], ...]) -> T:
    settings = get_settings()
    delay = settings.retry_backoff_seconds
    last_error: BaseException | None = None

    # Attempt 1 is the first try. Later attempts are retries.
    for attempt in range(1, settings.max_retries + 1):
        try:
            return action()
        except retry_on as exc:
            last_error = exc
            if attempt == settings.max_retries:
                break
            # Wait longer after each failure: 0.2s, then 0.4s, then 0.8s.
            time.sleep(delay)
            delay *= 2

    assert last_error is not None
    raise last_error