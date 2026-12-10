"""Pipedream YAML/MJS/Python component validator & local SaaS governance runner."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel

from licenseorbit.models import LicenseAuditDecision, PipedreamAuditSummary
from licenseorbit.saas_governor import evaluate_seat_utilization
from licenseorbit.store import LicenseOrbitStore


class PipedreamSpecValidation(BaseModel):
    """Validation output for Pipedream workflow YAML + ESM Node + Python components."""

    workflow_name: str
    trigger_cron: str
    steps_count: int
    mjs_component_valid: bool
    python_component_valid: bool
    is_valid_pipedream_bundle: bool


def validate_pipedream_bundle(pipedream_dir: str | Path) -> PipedreamSpecValidation:
    """Validate workflow YAML, defineComponent .mjs step & Python handler(pd) step."""
    base = Path(pipedream_dir)
    wf: dict[str, Any] = yaml.safe_load(
        (base / "workflows/dormant_seat_reclamation.workflow.yaml").read_text(encoding="utf-8")
    )
    mjs_text = (base / "components/audit_dormant_seats.mjs").read_text(encoding="utf-8")
    py_text = (base / "components/reclaim_license_step.py").read_text(encoding="utf-8")

    triggers = wf.get("triggers", [])
    cron = str(triggers[0].get("cron", "")) if triggers else ""
    steps = wf.get("steps", [])
    mjs_ok = "defineComponent" in mjs_text and "async run" in mjs_text
    py_ok = "def handler(pd" in py_text
    valid = bool(wf.get("name")) and len(steps) >= 2 and mjs_ok and py_ok
    return PipedreamSpecValidation(
        workflow_name=str(wf.get("name", "unnamed")),
        trigger_cron=cron,
        steps_count=len(steps),
        mjs_component_valid=mjs_ok,
        python_component_valid=py_ok,
        is_valid_pipedream_bundle=valid,
    )


def execute_pipedream_audit_locally(
    store: LicenseOrbitStore,
    run_id: str = "LOCAL-PD-01",
    dormancy_days_threshold: int = 45,
) -> PipedreamAuditSummary:
    """Run license reclamation & tier downgrade workflow locally."""
    seats = store.list_seats()
    decisions: list[LicenseAuditDecision] = []
    dups = 0

    for seat in seats:
        run_key = f"{run_id}:{seat.seat_id}"
        cached = store.get_decision(run_key)
        if cached is not None:
            dups += 1
            decisions.append(cached)
            continue

        dec = evaluate_seat_utilization(seat, dormancy_days_threshold=dormancy_days_threshold)
        store.save_decision(run_key, dec)
        if dec.action != "KEEP_ACTIVE":
            store.append_audit_event(
                ref_id=seat.seat_id,
                event_type=f"LICENSE_{dec.action}",
                actor="pipedream-workflow",
                payload={
                    "app": seat.saas_app,
                    "monthly_savings_usd": dec.monthly_savings_usd,
                    "reason": dec.reason,
                },
            )
        decisions.append(dec)

    reclaimed = [d for d in decisions if d.action == "RECLAIM_SEAT"]
    downgraded = [d for d in decisions if d.action == "DOWNGRADE_TO_VIEWER"]
    vips = [d for d in decisions if d.action == "EXEMPT_VIP_PRESERVED"]
    sav_mo = round(sum(d.monthly_savings_usd for d in decisions), 2)
    return PipedreamAuditSummary(
        run_id=run_id,
        seats_audited=len(decisions),
        reclaimed_count=len(reclaimed),
        downgraded_count=len(downgraded),
        vip_exempted_count=len(vips),
        monthly_savings_usd=sav_mo,
        annualized_savings_usd=round(sav_mo * 12.0, 2),
        duplicates_skipped=dups,
        audit_chain_valid=store.verify_audit_chain(),
        decisions=decisions,
    )
