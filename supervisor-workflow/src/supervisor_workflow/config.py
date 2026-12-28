"""Settings for Groq routing, Postgres checkpoints, retries, caps, and Redis."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

# config.py -> supervisor_workflow -> src -> project root
PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _load_env() -> None:
    # Other projects use .env. This project also accepts a local env file.
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    load_dotenv(PROJECT_ROOT / "env", override=True)


@dataclass(frozen=True)
class Settings:
    llm_provider: str
    groq_api_key: str
    groq_base_url: str
    groq_model: str
    groq_timeout_seconds: int
    database_url: str
    max_retries: int
    retry_backoff_seconds: float
    max_steps: int
    max_cost_usd: float
    input_cost_per_million: float
    output_cost_per_million: float
    redis_url: str
    redis_ttl_seconds: int


def get_settings() -> Settings:
    _load_env()
    return Settings(
        llm_provider=(os.getenv("LLM_PROVIDER") or "groq").strip().lower(),
        groq_api_key=(os.getenv("GROQ_API_KEY") or "").strip(),
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        groq_model=os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"),
        groq_timeout_seconds=int(os.getenv("GROQ_TIMEOUT_SECONDS", "30")),
        database_url=(os.getenv("DATABASE_URL") or "").strip(),
        max_retries=int(os.getenv("MAX_RETRIES", "3")),
        retry_backoff_seconds=float(os.getenv("RETRY_BACKOFF_SECONDS", "0.2")),
        max_steps=int(os.getenv("MAX_STEPS", "8")),
        max_cost_usd=float(os.getenv("MAX_COST_USD", "0.05")),
        input_cost_per_million=float(os.getenv("INPUT_COST_PER_MILLION", "0.20")),
        output_cost_per_million=float(os.getenv("OUTPUT_COST_PER_MILLION", "0.60")),
        redis_url=(os.getenv("REDIS_URL") or "redis://localhost:6379/0").strip(),
        redis_ttl_seconds=int(os.getenv("REDIS_TTL_SECONDS", "300")),
    )
