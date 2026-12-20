"""Settings for the research agent.

Step 1 reads the model settings.
Step 2 also reads the Tavily search settings.
Step 3 also reads the page fetch settings.
Step 4 also reads the fact extraction settings.
Later steps also read cache and report-saving settings.
"""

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
    tavily_api_key: str
    tavily_base_url: str
    tavily_max_results: int
    tavily_timeout_seconds: int
    page_timeout_seconds: int
    min_page_chars: int
    max_page_chars: int
    max_fact_pages: int
    max_facts_per_page: int
    fact_page_chars: int
    search_cache_enabled: bool
    save_reports: bool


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
        tavily_api_key=(os.getenv("TAVILY_API_KEY") or "").strip(),
        tavily_base_url=os.getenv("TAVILY_BASE_URL", "https://api.tavily.com"),
        tavily_max_results=int(os.getenv("TAVILY_MAX_RESULTS", "3")),
        tavily_timeout_seconds=int(os.getenv("TAVILY_TIMEOUT_SECONDS", "30")),
        page_timeout_seconds=int(os.getenv("PAGE_TIMEOUT_SECONDS", "15")),
        min_page_chars=int(os.getenv("MIN_PAGE_CHARS", "400")),
        max_page_chars=int(os.getenv("MAX_PAGE_CHARS", "8000")),
        max_fact_pages=int(os.getenv("MAX_FACT_PAGES", "5")),
        max_facts_per_page=int(os.getenv("MAX_FACTS_PER_PAGE", "3")),
        fact_page_chars=int(os.getenv("FACT_PAGE_CHARS", "2500")),
        search_cache_enabled=_env_flag("SEARCH_CACHE_ENABLED", True),
        save_reports=_env_flag("SAVE_REPORTS", True),
    )


def _env_flag(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None or not raw.strip():
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
