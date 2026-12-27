"""Billing specialist. Stage 1 looks up a local invoice file."""

from __future__ import annotations

import json
from pathlib import Path

from supervisor_workflow.schemas import SpecialistResult
from supervisor_workflow.state import WorkflowState

# agents/billing.py -> supervisor_workflow -> src -> project root
DATA_FILE = Path(__file__).resolve().parents[3] / "data" / "billing.json"


def billing_node(state: WorkflowState) -> dict:
    records = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    customer_id = state.get("customer_id", "C-100")
    record = records.get(customer_id, {})
    result = SpecialistResult(
        agent="billing",
        summary=record.get("note", "No billing record found."),
        details={
            "invoice_id": record.get("invoice_id", ""),
            "amount": record.get("amount", ""),
            "status": record.get("status", ""),
        },
    )
    # Copy lists before appending so the previous state stays unchanged.
    path = list(state.get("path") or [])
    path.append("billing")
    results = list(state.get("specialist_results") or [])
    results.append(result.model_dump())
    return {"path": path, "specialist_results": results}
