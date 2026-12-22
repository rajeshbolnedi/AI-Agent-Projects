"""Step 2 check: plan queries, then collect Tavily results for each query.

This does not fetch full pages. It only prints search hits.
"""

from __future__ import annotations

import sys

from research_agent.planning.planner import plan_search_queries
from research_agent.retrieval.search import collect_search_results


def show(question: str) -> None:
    print("=" * 60)
    print("QUESTION:", question)
    queries = plan_search_queries(question)
    print(f"QUERIES ({len(queries)}):")
    for index, query in enumerate(queries, start=1):
        print(f"  {index}. {query}")

    hits = collect_search_results(queries)
    print(f"\nSEARCH HITS ({len(hits)}):")
    current_query = None
    for hit in hits:
        if hit["query"] != current_query:
            current_query = hit["query"]
            print(f"\nQUERY: {current_query}")
        print(f"  - {hit['title']}")
        print(f"    {hit['url']}")
        snippet = hit["snippet"].replace("\n", " ")
        if len(snippet) > 180:
            snippet = snippet[:177] + "..."
        print(f"    {snippet}")


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or (
        "What is retrieval-augmented generation?"
    )
    show(question)


if __name__ == "__main__":
    main()
