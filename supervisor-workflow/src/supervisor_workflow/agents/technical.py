"""Technical specialist. Looks up a local issue file."""

from __future__ import annotations

import json
from pathlib import Path

from supervisor_workflow.agents.specialist import record_result
from supervisor_workflow.guardrails.caps import cap_reason, stop_for_cap
from supervisor_workflow.guardrails.retry import call_with_retry
from supervisor_workflow.models.schemas import SpecialistResult
from supervisor_workflow.models.state import WorkflowState

# agents/technical.py -> supervisor_workflow -> src -> project root
DATA_FILE = Path(__file__).resolve().parents[3] / "data" / "technical.json"


def technical_node(state: WorkflowState) -> dict:
    reason = cap_reason(state)
    if reason:
        return stop_for_cap(state, reason)

    def lookup() -> SpecialistResult:
        records = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        customer_id = state.get("customer_id", "C-100")
        record = records.get(customer_id, {})
        return SpecialistResult(
            agent="technical",
            summary=record.get("note", "No technical record found."),
            details={
                "issue_id": record.get("issue_id", ""),
                "symptom": record.get("symptom", ""),
            },
        )

    result = call_with_retry(lookup, retry_on=(OSError, json.JSONDecodeError))
    return record_result(state, "technical", result.model_dump())
