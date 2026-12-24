"""Full pipeline check: search, read, extract, write, check, and save.

This prints the cited report, the check notes, and the saved Markdown path.
"""

from __future__ import annotations

import sys

from research_agent.agents.pipeline import run_research


def show(question: str) -> None:
    print("=" * 60)
    print("QUESTION:", question)
    result = run_research(question)
    print(f"QUERIES: {len(result['queries'])}")
    print(f"KEPT PAGES: {len(result['pages'])}")
    print(f"FACTS: {len(result['facts'])}")
    print(f"SOURCES: {len(result['sources'])}")
    print()
    print(result["markdown"])
    if result.get("saved_path"):
        print("SAVED:", result["saved_path"])


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or (
        "What is retrieval-augmented generation?"
    )
    show(question)


if __name__ == "__main__":
    main()
