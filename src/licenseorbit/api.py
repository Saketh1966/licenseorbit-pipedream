"""FastAPI gateway for LicenseOrbit SaaS governance & Pipedream webhooks."""

from __future__ import annotations

import hmac
from pathlib import Path
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel

from licenseorbit.config import Settings, get_settings
from licenseorbit.models import PipedreamAuditSummary
from licenseorbit.pipedream_runner import (
    PipedreamSpecValidation,
    execute_pipedream_audit_locally,
    validate_pipedream_bundle,
)
from licenseorbit.saas_governor import generate_synthetic_saas_seats
from licenseorbit.store import LicenseOrbitStore


class AuditRequestBody(BaseModel):
    run_id: str = "API-PD-01"
    dormancy_days_threshold: int = 45


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    store = LicenseOrbitStore(cfg.db_path)

    app = FastAPI(
        title="LicenseOrbit — SaaS License Governance & Pipedream API",
        version="0.1.0",
        description="Automated dormant SaaS seat reclamation, tier downgrades & VIP guards.",
    )
    app.state.settings = cfg
    app.state.store = store

    def verify_api_key(x_api_key: str | None = Header(default=None)) -> None:
        if x_api_key is None or not hmac.compare_digest(x_api_key, cfg.api_key):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing X-API-Key header",
            )

    @app.get("/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": "0.1.0",
            "seats_tracked": len(store.list_seats()),
            "audit_chain_valid": store.verify_audit_chain(),
        }

    @app.post("/seed", dependencies=[Depends(verify_api_key)])
    def seed_seats(seed: int = 42, count: int = 120) -> dict[str, Any]:
        seats = generate_synthetic_saas_seats(seed=seed, count=count)
        store.reset()
        store.upsert_seats(seats)
        store.append_audit_event(
            ref_id="SAAS-SEED",
            event_type="SYNTHETIC_SAAS_SEATS_SEEDED",
            actor="api",
            payload={"seats": len(seats), "seed": seed},
        )
        return {"seats_seeded": len(seats)}

    @app.post(
        "/licenses/audit",
        response_model=PipedreamAuditSummary,
        dependencies=[Depends(verify_api_key)],
    )
    def run_audit(body: AuditRequestBody) -> PipedreamAuditSummary:
        return execute_pipedream_audit_locally(
            store,
            run_id=body.run_id,
            dormancy_days_threshold=body.dormancy_days_threshold,
        )

    @app.get("/pipedream/validate", response_model=PipedreamSpecValidation)
    def validate_pipedream() -> PipedreamSpecValidation:
        pd_dir = Path(__file__).resolve().parents[2] / "automation/pipedream"
        return validate_pipedream_bundle(pd_dir)

    @app.get("/audit")
    def get_audit(limit: int = 50) -> dict[str, Any]:
        return {
            "chain_valid": store.verify_audit_chain(),
            "events": store.list_audit_events(limit=limit),
        }

    return app


app = create_app()
