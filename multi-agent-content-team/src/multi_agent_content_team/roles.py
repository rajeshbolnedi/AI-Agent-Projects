"""Role cards for the four agents.

Step 1 defines who does what.
Later steps will call these agents for real.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentRole:
    name: str
    role: str
    goal: str
    tools: tuple[str, ...]
    output_format: str


PLANNER = AgentRole(
    name="planner",
    role="Turn one brief into a short article outline.",
    goal="Choose a title and 3-5 sections the writer can follow.",
    tools=(),
    output_format="Outline",
)

RESEARCHER = AgentRole(
    name="researcher",
    role="Fill the outline with facts from the web.",
    goal="Collect sourced claims for each outline section.",
    tools=("tavily_search",),
    output_format="FactPack",
)

WRITER = AgentRole(
    name="writer",
    role="Draft the article from the brief, outline, and facts.",
    goal="Write a clear article that stays inside the sourced facts.",
    tools=(),
    output_format="Draft",
)

REVIEWER = AgentRole(
    name="reviewer",
    role="Score the draft against a checklist.",
    goal="Pass the draft, or send concrete feedback back to the writer.",
    tools=(),
    output_format="Review",
)

TEAM = (PLANNER, RESEARCHER, WRITER, REVIEWER)