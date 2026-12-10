"""Typer CLI for LicenseOrbit SaaS utilization auditing & Pipedream verification."""

from __future__ import annotations

import json
from pathlib import Path

import typer
import uvicorn

from licenseorbit.config import get_settings
from licenseorbit.pipedream_runner import (
    execute_pipedream_audit_locally,
    validate_pipedream_bundle,
)
from licenseorbit.saas_governor import generate_synthetic_saas_seats
from licenseorbit.store import LicenseOrbitStore

app = typer.Typer(help="LicenseOrbit — SaaS Seat Reclamation & Pipedream CLI")


@app.command()
def seed(seed_value: int = 42, count: int = 120) -> None:
    """Seed synthetic multi-app SaaS license utilization dataset."""
    store = LicenseOrbitStore(get_settings().db_path)
    seats = generate_synthetic_saas_seats(seed=seed_value, count=count)
    store.reset()
    store.upsert_seats(seats)
    typer.echo(json.dumps({"seats_seeded": len(seats)}, indent=2))


@app.command("validate-pipedream")
def validate_pipedream(
    pipedream_dir: Path = Path("automation/pipedream"),
) -> None:
    """Validate Pipedream workflow YAML, Node .mjs & Python components."""
    rep = validate_pipedream_bundle(pipedream_dir)
    typer.echo(rep.model_dump_json(indent=2))
    if not rep.is_valid_pipedream_bundle:
        raise typer.Exit(code=1)


@app.command("run-audit")
def run_audit(run_id: str = "CLI-PD-01") -> None:
    """Run dormant seat reclamation & downgrade workflow locally."""
    store = LicenseOrbitStore(get_settings().db_path)
    summary = execute_pipedream_audit_locally(store, run_id=run_id)
    typer.echo(summary.model_dump_json(indent=2, exclude={"decisions"}))


@app.command()
def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start LicenseOrbit FastAPI gateway."""
    uvicorn.run("licenseorbit.api:app", host=host, port=port, reload=False)
