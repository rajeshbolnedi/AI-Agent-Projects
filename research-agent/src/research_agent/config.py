"""Settings for Step 1: talk to a model and plan search queries."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    groq_api_key: str
    groq_base_url: str
    groq_model: str
    groq_timeout_seconds: int
    min_queries: int
    max_queries: int


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    provider = (os.getenv("LLM_PROVIDER") or "groq").strip().lower()
    return Settings(
        llm_provider=provider,
        groq_api_key=groq_key,
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        groq_model=os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"),
        groq_timeout_seconds=int(os.getenv("GROQ_TIMEOUT_SECONDS", "30")),
        min_queries=int(os.getenv("MIN_QUERIES", "3")),
        max_queries=int(os.getenv("MAX_QUERIES", "5")),
    )
