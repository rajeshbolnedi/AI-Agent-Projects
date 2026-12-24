"""Offline checks for profiling, schema text, and code guardrails."""

from __future__ import annotations

import unittest
from pathlib import Path

from data_analyst_agent.data.profile import profile_source
from data_analyst_agent.data.schema import build_schema_text
from data_analyst_agent.guardrails.safety import UnsafeCodeError, check_code
from data_analyst_agent.prompts import load_prompt

CSV_PATH = Path(__file__).resolve().parents[1] / "data" / "sample_sales.csv"


class DataAnalystTests(unittest.TestCase):
    def test_sample_csv_has_region_and_revenue(self) -> None:
        profile = profile_source(CSV_PATH)
        names = [column["name"] for column in profile["columns"]]
        self.assertIn("region", names)
        self.assertIn("revenue", names)

    def test_schema_does_not_need_the_full_table(self) -> None:
        schema = build_schema_text(CSV_PATH)
        self.assertIn("region", schema)
        self.assertIn("revenue", schema)

    def test_delete_sql_is_blocked(self) -> None:
        with self.assertRaises(UnsafeCodeError):
            check_code("sql", "DELETE FROM sales")

    def test_select_sql_is_allowed(self) -> None:
        check_code("sql", "SELECT region, SUM(revenue) FROM sales GROUP BY region")

    def test_code_prompt_file_loads(self) -> None:
        self.assertIn("SELECT", load_prompt("code_prompt.txt"))


if __name__ == "__main__":
    unittest.main()
