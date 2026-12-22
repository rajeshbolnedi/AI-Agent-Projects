"""Run the full research pipeline for one question."""

from __future__ import annotations

from typing import Any

from research_agent.config import Settings, get_settings
from research_agent.planning.planner import plan_search_queries
from research_agent.retrieval.pages import collect_pages
from research_agent.retrieval.search import collect_search_results
from research_agent.retrieval.trust import rank_pages
from research_agent.storage.save import save_report_markdown
from research_agent.writing.check import append_check_markdown, check_report
from research_agent.writing.facts import extract_facts
from research_agent.writing.report import write_report


def run_research(question: str, settings: Settings | None = None) -> dict[str, Any]:
    """Plan, search, read, extract, write, check, and save one report."""
    settings = settings or get_settings()
    cleaned_question = question.strip()
    if not cleaned_question:
        raise ValueError("question is empty")

    queries = plan_search_queries(cleaned_question, settings)
    hits = collect_search_results(queries, settings)
    page_result = collect_pages(hits, settings)
    pages = rank_pages(page_result["pages"])
    facts = extract_facts(cleaned_question, pages, settings)
    report = write_report(cleaned_question, facts, settings)
    check = check_report(
        cleaned_question,
        report["report"],
        report["numbered_facts"],
        report["sources"],
        settings,
    )
    markdown = append_check_markdown(report["markdown"], check)
    saved_path = None
    if settings.save_reports:
        saved_path = str(save_report_markdown(cleaned_question, markdown))

    return {
        "question": cleaned_question,
        "queries": queries,
        "hits": hits,
        "pages": pages,
        "dropped": page_result["dropped"],
        "facts": facts,
        "report": report["report"],
        "sources": report["sources"],
        "numbered_facts": report["numbered_facts"],
        "check": check,
        "markdown": markdown,
        "saved_path": saved_path,
    }
