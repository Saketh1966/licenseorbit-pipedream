"""Pydantic v2 contracts for SaaS seats, telemetry utilization & license reclamation."""

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    """Return UTC ISO-8601 timestamp."""
    return datetime.now(tz=UTC).isoformat()


class SaasSeatAssignment(BaseModel):
    """SaaS seat allocation & 30-day activity telemetry for an employee."""

    seat_id: str = Field(..., min_length=3)
    user_email: str
    saas_app: Literal["Figma", "GitHub Enterprise", "Salesforce", "Datadog", "Notion"]
    license_tier: Literal["CREATOR_PRO", "ADMIN_FULL", "VIEWER_FREE"]
    monthly_cost_usd: float = Field(..., ge=0.0)
    viewer_downgrade_cost_usd: float = Field(default=0.0, ge=0.0)
    days_since_last_login: int = Field(..., ge=0)
    writes_last_30d: int = Field(..., ge=0)
    is_executive_exempt: bool = False


class LicenseAuditDecision(BaseModel):
    """Optimization action derived for one SaaS license seat."""

    seat_id: str
    user_email: str
    saas_app: str
    action: Literal[
        "RECLAIM_SEAT",
        "DOWNGRADE_TO_VIEWER",
        "KEEP_ACTIVE",
        "EXEMPT_VIP_PRESERVED",
    ]
    monthly_savings_usd: float
    annualized_savings_usd: float
    reason: str


class PipedreamAuditSummary(BaseModel):
    """Workflow execution rollup returned by LicenseOrbit."""

    run_id: str
    seats_audited: int
    reclaimed_count: int
    downgraded_count: int
    vip_exempted_count: int
    monthly_savings_usd: float
    annualized_savings_usd: float
    duplicates_skipped: int
    audit_chain_valid: bool
    decisions: list[LicenseAuditDecision]
