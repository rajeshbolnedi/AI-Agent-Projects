"""Stage 5 check: fail the first Groq call, then finish with one specialist result."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.agents.graph import run_request
from supervisor_workflow.llm import client
from supervisor_workflow.llm.client import ModelCallError

REQUEST = "I was charged twice on my invoice."
real_once = client._ask_text_once
calls = {"count": 0}


def flaky_once(system_prompt, user_message, settings, max_tokens=256):
    calls["count"] += 1
    if calls["count"] == 1:
        raise ModelCallError("Forced first routing failure.")
    return real_once(system_prompt, user_message, settings, max_tokens)


def main() -> None:
    print("=== Stage 5: retries, backoff, fallback, idempotency ===\n")
    client._ask_text_once = flaky_once
    try:
        result = run_request(REQUEST, thread_id="stage5-retry-1", approval="yes")
    finally:
        client._ask_text_once = real_once

    results = result.get("specialist_results") or []
    print("GROQ CALLS:", calls["count"])
    print("PATH:", " -> ".join(result.get("path") or []))
    print("RESULT COUNT:", len(results))
    print("ANSWER:", result.get("answer"))


if __name__ == "__main__":
    main()
