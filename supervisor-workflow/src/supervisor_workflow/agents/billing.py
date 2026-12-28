"""Billing specialist. Looks up a local invoice file."""

from __future__ import annotations

import json
from pathlib import Path

from supervisor_workflow.agents.specialist import record_result
from supervisor_workflow.guardrails.caps import cap_reason, stop_for_cap
from supervisor_workflow.guardrails.retry import call_with_retry
from supervisor_workflow.models.schemas import SpecialistResult
from supervisor_workflow.models.state import WorkflowState

# agents/billing.py -> supervisor_workflow -> src -> project root
DATA_FILE = Path(__file__).resolve().parents[3] / "data" / "billing.json"


def billing_node(state: WorkflowState) -> dict:
    reason = cap_reason(state)
    if reason:
        return stop_for_cap(state, reason)

    def lookup() -> SpecialistResult:
        records = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        customer_id = state.get("customer_id", "C-100")
        record = records.get(customer_id, {})
        return SpecialistResult(
            agent="billing",
            summary=record.get("note", "No billing record found."),
            details={
                "invoice_id": record.get("invoice_id", ""),
                "amount": record.get("amount", ""),
                "status": record.get("status", ""),
            },
        )

    result = call_with_retry(lookup, retry_on=(OSError, json.JSONDecodeError))
    return record_result(state, "billing", result.model_dump())
