"""Shapes passed between the supervisor and the specialists.

Stage 2 parses the Groq routing reply into RouteDecision.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

# The supervisor may choose one specialist, or FINISH to stop the graph.
AgentName = Literal["billing", "technical", "sales", "FINISH"]


class CustomerRequest(BaseModel):
    text: str = Field(min_length=1)
    customer_id: str = "C-100"


class RouteDecision(BaseModel):
    next_agent: AgentName
    reason: str


class SpecialistResult(BaseModel):
    agent: Literal["billing", "technical", "sales"]
    summary: str
    details: dict[str, str] = Field(default_factory=dict)
