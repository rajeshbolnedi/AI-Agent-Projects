"""Role cards for the supervisor and the three specialists.

Stage 2 uses these cards as the team contract.
The supervisor now asks Groq to choose the next specialist.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AgentRole:
    name: str
    role: str  # what this agent is responsible for
    goal: str  # the result this agent should produce
    tools: tuple[str, ...]
    output_format: str  # the schema name this agent returns


SUPERVISOR = AgentRole(
    name="supervisor",
    role="Read one customer request and choose the next specialist.",
    goal="Send billing, technical, or sales work to the matching agent, then finish.",
    tools=(),
    output_format="RouteDecision",
)

BILLING = AgentRole(
    name="billing",
    role="Handle invoices, charges, refunds, and payment questions.",
    goal="Look up the invoice and return a billing answer.",
    tools=("lookup_invoice",),
    output_format="SpecialistResult",
)

TECHNICAL = AgentRole(
    name="technical",
    role="Handle login, errors, and product breakage.",
    goal="Look up the known issue and return a technical answer.",
    tools=("lookup_issue",),
    output_format="SpecialistResult",
)

SALES = AgentRole(
    name="sales",
    role="Handle plans, pricing, upgrades, and demos.",
    goal="Look up the plan and return a sales answer.",
    tools=("lookup_plan",),
    output_format="SpecialistResult",
)

TEAM = (SUPERVISOR, BILLING, TECHNICAL, SALES)
