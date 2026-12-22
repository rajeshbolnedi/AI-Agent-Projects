"""Settings for talking to Groq and running analysis code.

Step 2 starts using the Groq settings.
Step 3 also reads the code timeout.
Step 4 also reads the retry limit.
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
    code_timeout_seconds: int
    max_retries: int


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    return Settings(
        llm_provider=(os.getenv("LLM_PROVIDER") or "groq").strip().lower(),
        groq_api_key=(os.getenv("GROQ_API_KEY") or "").strip(),
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        groq_model=os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"),
        groq_timeout_seconds=int(os.getenv("GROQ_TIMEOUT_SECONDS", "30")),
        code_timeout_seconds=int(os.getenv("CODE_TIMEOUT_SECONDS", "10")),
        max_retries=int(os.getenv("MAX_RETRIES", "3")),
    )
