"""Step 5 check: extract facts, then write a cited report.

This does not check disagreements yet. It prints the report and sources.
"""

from __future__ import annotations

import sys

from research_agent.facts import extract_facts
from research_agent.pages import collect_pages
from research_agent.planner import plan_search_queries
from research_agent.report import write_report
from research_agent.search import collect_search_results


def show(question: str) -> None:
    print("=" * 60)
    print("QUESTION:", question)
    queries = plan_search_queries(question)
    hits = collect_search_results(queries)
    pages = collect_pages(hits)["pages"]
    facts = extract_facts(question, pages)
    result = write_report(question, facts)

    print(f"FACTS: {len(facts)}")
    print(f"SOURCES: {len(result['sources'])}")
    print()
    print(result["markdown"])


def main() -> None:
    question = " ".join(sys.argv[1:]).strip() or (
        "What is retrieval-augmented generation?"
    )
    show(question)


if __name__ == "__main__":
    main()
