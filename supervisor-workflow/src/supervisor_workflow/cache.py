"""Short-lived run cache in Redis.

Stage 9 stores the latest public run view under thread_id.
Postgres remains the checkpoint source of truth.
"""

from __future__ import annotations

import json

import redis

from supervisor_workflow import config

CACHE_PREFIX = "supervisor:run:"


def _client() -> redis.Redis:
    settings = config.get_settings()
    if not settings.redis_url:
        raise ValueError("REDIS_URL is missing. Add it to the local env file.")
    return redis.Redis.from_url(settings.redis_url, decode_responses=True)


def cache_key(thread_id: str) -> str:
    return f"{CACHE_PREFIX}{thread_id}"


def get_run(thread_id: str) -> dict | None:
    raw = _client().get(cache_key(thread_id))
    if not raw:
        return None
    return json.loads(raw)


def set_run(thread_id: str, view: dict) -> None:
    settings = config.get_settings()
    _client().set(cache_key(thread_id), json.dumps(view), ex=settings.redis_ttl_seconds)


def ping() -> bool:
    return bool(_client().ping())
