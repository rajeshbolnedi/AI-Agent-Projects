"""Send one prompt to Groq and return the model text.

This file only talks to the model.
It does not choose billing, technical, or sales.
The supervisor reads the returned text and turns it into a RouteDecision.
Stage 5 retries a failed Groq call with backoff.
Stage 6 also returns token counts so the run can track cost.
"""

from __future__ import annotations

from dataclasses import dataclass

import httpx

from supervisor_workflow.config import Settings, get_settings
from supervisor_workflow.guardrails.retry import call_with_retry

# Used when the local env file has no GROQ_BASE_URL.
DEFAULT_GROQ_BASE_URL = "https://api.groq.com/openai/v1"
# Used when the local env file has no GROQ_MODEL.
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"


class ModelCallError(Exception):
    """A model request failed.

    Stage 5 retries this error. If every try fails, the supervisor falls back.
    """

    def __init__(self, detail: str):
        super().__init__(detail)
        # Keep the original failure text for logs or a later retry stage.
        self.detail = detail


@dataclass(frozen=True)
class ModelReply:
    text: str
    input_tokens: int
    output_tokens: int


def ask_text(
    system_prompt: str,
    user_message: str,
    settings: Settings | None = None,
    max_tokens: int = 256,
) -> str:
    """Ask Groq and retry ModelCallError with backoff."""
    return ask_reply(system_prompt, user_message, settings, max_tokens).text


def ask_reply(
    system_prompt: str,
    user_message: str,
    settings: Settings | None = None,
    max_tokens: int = 256,
) -> ModelReply:
    """Ask Groq, retry a failed call, and return text plus token counts."""
    settings = settings or get_settings()
    return call_with_retry(
        lambda: _ask_text_once(system_prompt, user_message, settings, max_tokens),
        retry_on=(ModelCallError,),
    )


def _ask_text_once(
    system_prompt: str,
    user_message: str,
    settings: Settings,
    max_tokens: int = 256,
) -> ModelReply:
    """Ask Groq once and return the reply text plus token counts.

    system_prompt: the routing rules from prompts/route_prompt.txt
    user_message: the customer request
    settings: loaded from env by ask_text()
    max_tokens: routing replies are short, so 256 is enough
    """
    # Stage 2 only talks to Groq.
    if settings.llm_provider != "groq":
        raise ValueError(
            f"Unknown LLM_PROVIDER '{settings.llm_provider}'. Stage 2 uses groq."
        )

    # Without a key, Groq will reject the call. Fail here with a clear message.
    if not settings.groq_api_key:
        raise ValueError("GROQ_API_KEY is missing. Add it to the local env file.")

    # Groq chat needs a model name. Fall back if env did not set one.
    model = settings.groq_model or DEFAULT_GROQ_MODEL
    # Groq chat lives under /chat/completions on this base URL.
    base_url = (settings.groq_base_url or DEFAULT_GROQ_BASE_URL).rstrip("/")

    # This is the JSON body Groq expects for one chat turn.
    payload = {
        "model": model,
        "messages": [
            # System message: how to route.
            {"role": "system", "content": system_prompt},
            # User message: the actual customer request.
            {"role": "user", "content": user_message},
        ],
        # 0.0 keeps routing stable for the same request.
        "temperature": 0.0,
        "max_tokens": max_tokens,
    }
    url = f"{base_url}/chat/completions"
    headers = {
        # Groq authenticates with a Bearer token.
        "Authorization": f"Bearer {settings.groq_api_key}",
        "Content-Type": "application/json",
    }

    try:
        # timeout comes from GROQ_TIMEOUT_SECONDS so a hung call cannot wait forever.
        with httpx.Client(timeout=settings.groq_timeout_seconds) as client:
            response = client.post(url, json=payload, headers=headers)
            # HTTP 4xx/5xx means Groq refused or failed the call.
            if response.is_error:
                raise ModelCallError(
                    f"Groq returned HTTP {response.status_code}: {response.text[:500]}"
                )
            # Successful replies are JSON with a choices list.
            data = response.json()
    except httpx.HTTPError as exc:
        # Network errors, timeouts, and DNS failures land here.
        raise ModelCallError(f"Groq request failed: {exc}") from exc

    # Groq puts the first answer in choices[0].message.content.
    choice = (data.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    text = (message.get("content") or "").strip()
    if not text:
        raise ModelCallError("Groq returned an empty reply.")

    usage = data.get("usage") or {}
    # Return raw text. parse_route_decision() in the supervisor will read the JSON.
    return ModelReply(
        text=text,
        input_tokens=int(usage.get("prompt_tokens") or 0),
        output_tokens=int(usage.get("completion_tokens") or 0),
    )
