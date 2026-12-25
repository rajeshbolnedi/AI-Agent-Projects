"""Output shapes for the content team.

Step 1 names each agent's output.
Step 2 will parse real model replies into these models.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Brief(BaseModel):
    topic: str
    audience: str = "general readers"
    goal: str = "explain the topic clearly"


class OutlineSection(BaseModel):
    heading: str
    points: list[str] = Field(min_length=1)


class Outline(BaseModel):
    title: str
    sections: list[OutlineSection] = Field(min_length=1)


class Fact(BaseModel):
    claim: str
    source_url: str
    section_heading: str


class FactPack(BaseModel):
    facts: list[Fact] = Field(min_length=1)


class Draft(BaseModel):
    title: str
    body: str


class Review(BaseModel):
    score: int = Field(ge=1, le=10)
    passed: bool
    feedback: list[str] = Field(default_factory=list)