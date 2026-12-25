"""Print the Step 1 team contract."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from multi_agent_content_team.roles import TEAM
from multi_agent_content_team.schemas import Brief


def main() -> None:
    brief = Brief(
        topic="How retrieval-augmented generation works",
        audience="developers new to GenAI",
        goal="explain RAG in plain language",
    )
    print("BRIEF")
    print(brief.model_dump_json(indent=2))
    print()
    for agent in TEAM:
        print(agent.name.upper())
        print(f"  role: {agent.role}")
        print(f"  goal: {agent.goal}")
        print(f"  tools: {', '.join(agent.tools) or 'none'}")
        print(f"  output: {agent.output_format}")
        print()


if __name__ == "__main__":
    main()