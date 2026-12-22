"""Step 1 check: profile the sample CSV and the sample SQLite database.

No model is involved. This only loads the data and prints the profile.
"""

from __future__ import annotations

import sys
from pathlib import Path

from data_analyst_agent.data.load import DataLoadError
from data_analyst_agent.data.profile import format_profile, profile_source

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCES = [
    PROJECT_ROOT / "data" / "sample_sales.csv",
    PROJECT_ROOT / "data" / "sample_sales.sqlite",
]


def show(path: Path) -> None:
    print("=" * 60)
    profile = profile_source(path)
    print(format_profile(profile))
    print()


def main() -> None:
    sources = [Path(item) for item in sys.argv[1:]] or DEFAULT_SOURCES
    try:
        for path in sources:
            show(path)
    except DataLoadError as exc:
        print(f"Could not profile the data: {exc}")
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
