"""Stage 9 check: call the API, approve billing, and read the Redis cache."""

from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from supervisor_workflow.api import app
from supervisor_workflow.storage.cache import cache_key, _client

client = TestClient(app)


def show(title: str, payload: dict) -> None:
    print(title)
    print("STATUS:", payload.get("status"))
    print("PATH:", " -> ".join(payload.get("path") or []) or "(none)")
    print("SOURCE:", payload.get("source"))
    print("ANSWER:", payload.get("answer"))
    print()


def main() -> None:
    print("=== Stage 9: FastAPI and Redis ===\n")

    health = client.get("/health")
    print("HEALTH:", health.status_code, health.json())
    print()

    technical = client.post(
        "/runs",
        json={"request": "I cannot login, the page keeps looping."},
    )
    show("TECHNICAL RUN", technical.json())

    billing = client.post(
        "/runs",
        json={"request": "I was charged twice on my invoice."},
    )
    paused = billing.json()
    show("BILLING PAUSED", paused)

    approved = client.post(
        f"/runs/{paused['thread_id']}/approval",
        json={"decision": "yes"},
    )
    show("BILLING APPROVED", approved.json())

    # Drop the cache so the next read has to refill it from Postgres.
    _client().delete(cache_key(paused["thread_id"]))
    from_postgres = client.get(f"/runs/{paused['thread_id']}")
    show("READ FROM POSTGRES", from_postgres.json())

    from_redis = client.get(f"/runs/{paused['thread_id']}")
    show("READ FROM REDIS", from_redis.json())


if __name__ == "__main__":
    main()
