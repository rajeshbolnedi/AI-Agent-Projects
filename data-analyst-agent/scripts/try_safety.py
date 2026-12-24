"""Step 6 check: block unsafe operations, and still allow a read-only query."""

from __future__ import annotations

from pathlib import Path

from data_analyst_agent.sandbox.runner import CodeRunError, run_analysis_code
from data_analyst_agent.guardrails.safety import UnsafeCodeError, check_code

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = PROJECT_ROOT / "data" / "sample_sales.csv"

BLOCKED_CASES = [
    ("python", "import os\nresult = 1", "import"),
    ("python", "open('data/sample_sales.csv', 'w')\nresult = 1", "open"),
    ("python", "df.to_csv('hacked.csv')\nresult = 1", "to_csv"),
    ("python", "pd.read_csv('https://example.com/data.csv')\nresult = 1", "read_csv"),
    ("sql", "DELETE FROM sales", "DELETE"),
    ("sql", "DROP TABLE sales", "DROP"),
    ("sql", "UPDATE sales SET revenue = 0", "UPDATE"),
]


def expect_blocked(language: str, code: str, label: str) -> None:
    print("-" * 60)
    print("BLOCKED CASE:", label)
    print(code)
    try:
        check_code(language, code)
    except UnsafeCodeError as exc:
        print("SAFETY CHECK:", exc)
    else:
        raise SystemExit(f"Safety check did not block: {label}")

    try:
        run_analysis_code(CSV_PATH, language, code)
    except CodeRunError as exc:
        print("RUNNER:", exc)
        print("Blocked as expected.")
        return
    raise SystemExit(f"Runner did not block: {label}")


def expect_allowed() -> None:
    print("-" * 60)
    print("ALLOWED CASE: read-only revenue by region")
    result = run_analysis_code(
        CSV_PATH,
        "sql",
        "SELECT region, SUM(revenue) AS total_revenue FROM sales GROUP BY region",
    )
    print("ROWS:", result["rows"])
    if result["row_count"] != 4:
        raise SystemExit("Safe query should still return 4 regions.")
    print("Safe query: passed")


def main() -> None:
    for language, code, label in BLOCKED_CASES:
        expect_blocked(language, code, label)
    expect_allowed()
    print("=" * 60)
    print("Safety check: passed")


if __name__ == "__main__":
    main()
