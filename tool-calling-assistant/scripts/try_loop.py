"""Step 5 check: loop until a final answer, with a maximum of 5 steps."""

from __future__ import annotations

import json
import sys

from tool_calling_assistant.agents.loop import run_agent
from tool_calling_assistant.config import get_settings


def main() -> None:
    prompt = " ".join(sys.argv[1:]) or "What is 2 + 2, and what's the weather in London?"
    settings = get_settings()
    print("USER:", prompt)
    print("MAX STEPS:", settings.max_steps)

    result = run_agent(prompt, settings)
    print("PROVIDER:", result["provider"], result["model"])
    print("STEPS:", result["steps"])
    print("STOPPED:", result["stopped_reason"])

    if result["tool_runs"]:
        print("\nTOOLS CALLED:")
        print(json.dumps(result["tool_runs"], indent=2))
    else:
        print("\nTOOLS CALLED: none")

    print("\nFINAL:", result["answer"])


if __name__ == "__main__":
    main()
