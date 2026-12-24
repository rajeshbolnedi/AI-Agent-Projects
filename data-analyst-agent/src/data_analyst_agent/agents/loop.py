"""Step 4: if the code fails, send the error back so Groq can fix it.

The loop:
1. write code, or start from a given first snippet
2. run it in the sandbox
3. if it fails, send the error back to Groq
4. stop after max_retries repair attempts
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from data_analyst_agent.agents.code_writer import CodeWriteError, write_analysis_code
from data_analyst_agent.config import Settings, get_settings
from data_analyst_agent.sandbox.runner import CodeRunError, run_analysis_code


class RetryLimitError(Exception):
    """The code still failed after the allowed retries."""


def run_with_retries(
    path: str | Path,
    question: str,
    settings: Settings | None = None,
    initial_language: str | None = None,
    initial_code: str | None = None,
) -> dict[str, Any]:
    """Write and run analysis code, repairing failures up to max_retries times."""
    settings = settings or get_settings()
    attempts: list[dict[str, Any]] = []
    language = initial_language
    code = initial_code
    error: str | None = None

    # First try, then up to max_retries repairs.
    for attempt_number in range(1, settings.max_retries + 2):
        if code is None:
            written = write_analysis_code(
                path,
                question,
                previous_language=language,
                previous_code=attempts[-1]["code"] if attempts else None,
                error=error,
            )
            language = written["language"]
            code = written["code"]

        attempt = {
            "attempt": attempt_number,
            "language": language,
            "code": code,
            "error": None,
            "result": None,
        }
        try:
            result = run_analysis_code(path, language or "", code or "", settings)
        except (CodeRunError, CodeWriteError) as exc:
            error = str(exc)
            attempt["error"] = error
            attempts.append(attempt)
            code = None
            if attempt_number > settings.max_retries:
                raise RetryLimitError(
                    f"The code still failed after {settings.max_retries} retries. Last error: {error}"
                ) from exc
            continue

        attempt["result"] = result
        attempts.append(attempt)
        return {
            "ok": True,
            "question": question,
            "language": language,
            "code": code,
            "result": result,
            "attempts": attempts,
            "retries_used": len(attempts) - 1,
        }

    raise RetryLimitError("The retry loop ended without a result.")
