"""HTTP API for the supervisor workflow.

Stage 9 exposes start, read, and approval routes.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from supervisor_workflow.api.runs import approve_run, read_run, start_run
from supervisor_workflow.api.visualize import graph_mermaid
from supervisor_workflow.storage.cache import ping

app = FastAPI(title="Supervisor Workflow")


class StartBody(BaseModel):
    request: str = Field(min_length=1)
    customer_id: str = "C-100"


class ApprovalBody(BaseModel):
    decision: str = Field(min_length=1)


@app.get("/health")
def health() -> dict:
    return {"ok": True, "redis": ping()}


@app.get("/graph")
def graph() -> dict:
    return {"mermaid": graph_mermaid()}


@app.post("/runs")
def create_run(body: StartBody) -> dict:
    return start_run(body.request, body.customer_id)


@app.get("/runs/{thread_id}")
def get_existing_run(thread_id: str) -> dict:
    try:
        return read_run(thread_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Run not found.") from exc


@app.post("/runs/{thread_id}/approval")
def approve_existing_run(thread_id: str, body: ApprovalBody) -> dict:
    try:
        return approve_run(thread_id, body.decision)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
