"""Step 6: turn tool failures into clear messages the model can read.

Also keep model-call failures safe for the chat. The detailed error goes to logs.
"""

from __future__ import annotations

import httpx
from pydantic import ValidationError

SAFE_MODEL_ERROR = "The model request failed. Please try again."


def user_facing_model_error(exc: Exception) -> str:
    """Return a short chat message. Do not include provider response text."""
    text = str(exc)
    if "GROQ_API_KEY is missing" in text:
        return "The Groq API key is missing. Add GROQ_API_KEY to .env."
    if "Unknown LLM_PROVIDER" in text:
        return "The model provider setting is invalid. Use groq or ollama."
    return SAFE_MODEL_ERROR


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
            f"Tool {tool_name} failed because the weather service returned an error. "
            "Tell the user the service is unavailable."
        )
    return f"Tool {tool_name} failed: {exc}"
