"""Tests for LicenseOrbit Pipedream workflow specs, seat reclamation, VIP guards & API."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from licenseorbit.api import create_app
from licenseorbit.cli import app as cli_app
from licenseorbit.config import Settings
from licenseorbit.pipedream_runner import (
    execute_pipedream_audit_locally,
    validate_pipedream_bundle,
)
from licenseorbit.saas_governor import (
    generate_synthetic_saas_seats,
    naive_auto_renew_all_seats_savings,
)
from licenseorbit.store import LicenseOrbitStore


def test_pipedream_bundle_valid() -> None:
    root = Path(__file__).resolve().parent.parent
    rep = validate_pipedream_bundle(root / "automation/pipedream")
    assert rep.is_valid_pipedream_bundle is True
    assert rep.mjs_component_valid is True
    assert rep.python_component_valid is True
    assert rep.steps_count == 2


def test_seat_reclamation_tier_downgrade_vip_guard_and_idempotency() -> None:
    store = LicenseOrbitStore(":memory:")
    seats = generate_synthetic_saas_seats(seed=42, count=60)
    store.upsert_seats(seats)
    assert naive_auto_renew_all_seats_savings() == 0.0

    summary = execute_pipedream_audit_locally(
        store, run_id="TEST-PD-01", dormancy_days_threshold=45
    )
    assert summary.seats_audited == 60
    assert summary.reclaimed_count == 12
    assert summary.downgraded_count == 12
    assert summary.vip_exempted_count >= 2
    assert summary.annualized_savings_usd > 0

    replay = execute_pipedream_audit_locally(store, run_id="TEST-PD-01")
    assert replay.duplicates_skipped == 60
    assert replay.audit_chain_valid is True


def test_api_security_cli_and_tamper_detection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "lo_api.db"
    cfg = Settings(db_path=str(db_file), api_key="lo-secret-key")
    client = TestClient(create_app(cfg))

    assert client.get("/health").status_code == 200
    assert client.get("/pipedream/validate").json()["is_valid_pipedream_bundle"] is True
    assert client.post("/seed").status_code == 401
    assert (
        client.post("/seed?seed=42&count=30", headers={"X-API-Key": "lo-secret-key"}).status_code
        == 200
    )

    aud = client.post(
        "/licenses/audit",
        json={"run_id": "API-PD-1", "dormancy_days_threshold": 45},
        headers={"X-API-Key": "lo-secret-key"},
    )
    assert aud.status_code == 200
    assert aud.json()["seats_audited"] == 30
    assert client.get("/audit").json()["chain_valid"] is True

    monkeypatch.setenv("LICENSEORBIT_DB_PATH", str(tmp_path / "cli_lo.db"))
    runner = CliRunner()
    assert runner.invoke(cli_app, ["validate-pipedream"]).exit_code == 0
    assert runner.invoke(cli_app, ["seed", "--count", "10"]).exit_code == 0

    with sqlite3.connect(db_file) as conn:
        conn.execute("UPDATE audit_events SET actor = 'tamper' WHERE seq = 1")
        conn.commit()
    assert LicenseOrbitStore(str(db_file)).verify_audit_chain() is False
