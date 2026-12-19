"""Settings for talking to a model. Step 2 starts using these."""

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
    ollama_base_url: str
    ollama_model: str
    ollama_timeout_seconds: int
    max_steps: int
    tool_timeout_seconds: int

    @property
    def active_model(self) -> str:
        if self.llm_provider == "ollama":
            return self.ollama_model
        return self.groq_model


def get_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env", override=True)
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    provider = (os.getenv("LLM_PROVIDER") or "").strip().lower()
    if not provider:
        provider = "groq" if groq_key else "ollama"
    return Settings(
        llm_provider=provider,
        groq_api_key=groq_key,
        groq_base_url=os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        groq_model=os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b"),
        groq_timeout_seconds=int(os.getenv("GROQ_TIMEOUT_SECONDS", "30")),
        ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        ollama_model=os.getenv("OLLAMA_MODEL", "qwen3:4b"),
        ollama_timeout_seconds=int(os.getenv("OLLAMA_TIMEOUT_SECONDS", "600")),
        max_steps=int(os.getenv("MAX_STEPS", "5")),
        tool_timeout_seconds=int(os.getenv("TOOL_TIMEOUT_SECONDS", "10")),
    )
