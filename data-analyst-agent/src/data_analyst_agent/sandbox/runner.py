"""Step 3 and Step 6: run model-written Python or SQL with a time limit.

The runner starts a separate process. If the code takes too long, the process is stopped.
The full dataset stays on disk. The worker loads it only when the code runs.
Unsafe code is blocked before it runs.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from data_analyst_agent.config import Settings, get_settings
from data_analyst_agent.guardrails.safety import UnsafeCodeError, check_code


class CodeRunError(Exception):
    """The analysis code failed or timed out."""


def run_analysis_code(
    path: str | Path,
    language: str,
    code: str,
    settings: Settings | None = None,
) -> dict[str, Any]:
    """Run one Python or SQL snippet and return a small result table."""
    settings = settings or get_settings()
    try:
        check_code(language, code)
    except UnsafeCodeError as exc:
        raise CodeRunError(str(exc)) from exc
    payload = {
        "path": str(Path(path).resolve()),
        "language": language,
        "code": code,
    }
    try:
        completed = subprocess.run(
            [sys.executable, "-m", "data_analyst_agent.sandbox.worker"],
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            timeout=settings.code_timeout_seconds,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CodeRunError(
            f"The code ran longer than {settings.code_timeout_seconds} seconds and was stopped."
        ) from exc

    if completed.returncode != 0:
        detail = _worker_error(completed.stdout, completed.stderr)
        raise CodeRunError(detail[:1000])

    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        raise CodeRunError("The sandbox returned a reply that was not JSON.") from exc
    if not result.get("ok"):
        raise CodeRunError(str(result.get("error") or "The code failed."))
    return result


def _worker_error(stdout: str, stderr: str) -> str:
    """Prefer the worker's JSON error text over the raw process output."""
    try:
        payload = json.loads(stdout or "")
    except json.JSONDecodeError:
        payload = None
    if isinstance(payload, dict) and payload.get("error"):
        return str(payload["error"]).strip()
    return (stderr or stdout or "unknown error").strip()
