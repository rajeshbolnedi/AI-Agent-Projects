"""Step 3 check: search, then fetch and clean pages.

This does not extract facts. It prints kept pages and dropped pages.
"""

from __future__ import annotations

import sys

from research_agent.planning.planner import plan_search_queries
from research_agent.retrieval.pages import collect_pages
from research_agent.retrieval.search import collect_search_results


def show(question: str) -> None:
    print("=" * 60)
    print("QUESTION:", question)
    queries = plan_search_queries(question)
    hits = collect_search_results(queries)
    result = collect_pages(hits)
    pages = result["pages"]
    dropped = result["dropped"]

    print(f"SEARCH HITS: {len(hits)}")
    print(f"KEPT PAGES: {len(pages)}")
    print(f"DROPPED PAGES: {len(dropped)}")

    print("\nKEPT:")
    for index, page in enumerate(pages, start=1):
        preview = page["text"][:180]
        print(f"  {index}. {page['title']}")
        print(f"     {page['url']}")
        print(f"     chars={len(page['text'])} preview={preview}...")

    print("\nDROPPED:")
    if not dropped:
        print("  none")
    for item in dropped:
        print(f"  - {item['reason']}: {item['url']}")


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or (
        "What is retrieval-augmented generation?"
    )
    show(question)


if __name__ == "__main__":
    main()
