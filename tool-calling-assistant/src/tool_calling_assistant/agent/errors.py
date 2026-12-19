"""Step 6: turn tool failures into clear messages the model can read."""

from __future__ import annotations

import httpx
from pydantic import ValidationError


def format_tool_error(tool_name: str, exc: Exception) -> str:
    if isinstance(exc, ValidationError):
        details = "; ".join(
            f"{'.'.join(str(part) for part in err['loc'])}: {err['msg']}"
            for err in exc.errors()
        )
        return (
            f"Invalid arguments for {tool_name}: {details}. "
            "Fix the arguments and call the tool again if needed."
        )
    if isinstance(exc, TimeoutError):
        return (
            f"Tool {tool_name} timed out. "
            "Tell the user the lookup took too long and offer to try again."
        )
    if isinstance(exc, httpx.TimeoutException):
        return (
            f"Tool {tool_name} timed out. "
            "Tell the user the lookup took too long and offer to try again."
        )
    if isinstance(exc, httpx.HTTPError):
        return (
            f"Tool {tool_name} failed because the weather service returned an error: {exc}. "
            "Tell the user the service is unavailable."
        )
    return f"Tool {tool_name} failed: {exc}"
