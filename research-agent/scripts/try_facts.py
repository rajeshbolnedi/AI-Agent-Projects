"""Step 4 check: clean pages, then extract facts with source URLs.

This does not write the final report. It only prints the facts.
"""

from __future__ import annotations

import sys

from research_agent.planning.planner import plan_search_queries
from research_agent.retrieval.pages import collect_pages
from research_agent.retrieval.search import collect_search_results
from research_agent.writing.facts import extract_facts


def show(question: str) -> None:
    print("=" * 60)
    print("QUESTION:", question)
    queries = plan_search_queries(question)
    hits = collect_search_results(queries)
    pages = collect_pages(hits)["pages"]
    facts = extract_facts(question, pages)

    print(f"KEPT PAGES: {len(pages)}")
    print(f"FACTS ({len(facts)}):")
    for index, item in enumerate(facts, start=1):
        print(f"  {index}. {item['fact']}")
        print(f"     source_url: {item['source_url']}")


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or (
        "What is retrieval-augmented generation?"
    )
    show(question)


if __name__ == "__main__":
    main()
