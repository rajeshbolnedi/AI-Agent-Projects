"""Step 1 check: turn a question into 3-5 search queries.

This does not search the web. It only prints the queries.
"""

from __future__ import annotations

import sys

from research_agent.planning.planner import plan_search_queries


def show(question: str) -> None:
    print("=" * 60)
    print("QUESTION:", question)
    queries = plan_search_queries(question)
    print(f"QUERIES ({len(queries)}):")
    for index, query in enumerate(queries, start=1):
        print(f"  {index}. {query}")


def main() -> None:
    questions = sys.argv[1:] or [
        "What is retrieval-augmented generation?",
        "How do heat pumps work in cold climates?",
    ]
    for question in questions:
        show(question)
        print()


if __name__ == "__main__":
    main()
