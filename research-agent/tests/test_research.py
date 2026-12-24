"""Offline checks for URL cleaning, query parsing, and citation guardrails."""

from __future__ import annotations

import unittest

from research_agent.agents.planner import check_query_count, parse_query_list
from research_agent.config import get_settings
from research_agent.guardrails.citations import find_citation_problems
from research_agent.prompts import load_prompt
from research_agent.retrieval.pages import normalize_url


class ResearchAgentTests(unittest.TestCase):
    def test_normalize_url_drops_fragment_and_case(self) -> None:
        self.assertEqual(
            normalize_url("https://Example.com/rag/#top"),
            "https://example.com/rag",
        )

    def test_parse_query_list(self) -> None:
        queries = parse_query_list(
            '{"queries": ["what is rag", "retrieval augmented generation", "rag citations"]}'
        )
        self.assertEqual(len(queries), 3)

    def test_query_count_guardrail(self) -> None:
        settings = get_settings()
        with self.assertRaises(ValueError):
            check_query_count(["only one"], settings)

    def test_missing_citation_is_flagged(self) -> None:
        problems = find_citation_problems(
            "Retrieval augmented generation uses outside documents before answering.",
            ["https://example.com/rag"],
        )
        self.assertTrue(problems)

    def test_query_prompt_file_loads(self) -> None:
        self.assertIn("search queries", load_prompt("query_prompt.txt"))


if __name__ == "__main__":
    unittest.main()
