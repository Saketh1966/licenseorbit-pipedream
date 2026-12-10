"""SaaS seat inactivity classification, tier-downgrade optimizer & VIP guardrails."""

from __future__ import annotations

import random

from licenseorbit.models import LicenseAuditDecision, SaasSeatAssignment


def evaluate_seat_utilization(
    seat: SaasSeatAssignment, dormancy_days_threshold: int = 45
) -> LicenseAuditDecision:
    """Decide reclaim, tier downgrade, keep, or VIP exemption per SaaS seat."""
    if seat.is_executive_exempt:
        return LicenseAuditDecision(
            seat_id=seat.seat_id,
            user_email=seat.user_email,
            saas_app=seat.saas_app,
            action="EXEMPT_VIP_PRESERVED",
            monthly_savings_usd=0.0,
            annualized_savings_usd=0.0,
            reason="Protected by VIP/Executive governance exemption",
        )

    if seat.days_since_last_login >= dormancy_days_threshold and seat.monthly_cost_usd > 0:
        sav_mo = round(seat.monthly_cost_usd, 2)
        return LicenseAuditDecision(
            seat_id=seat.seat_id,
            user_email=seat.user_email,
            saas_app=seat.saas_app,
            action="RECLAIM_SEAT",
            monthly_savings_usd=sav_mo,
            annualized_savings_usd=round(sav_mo * 12.0, 2),
            reason=(
                f"Zero logins for {seat.days_since_last_login}d "
                f"(>= {dormancy_days_threshold}d)"
            ),
        )

    if (
        seat.license_tier in ("CREATOR_PRO", "ADMIN_FULL")
        and seat.writes_last_30d == 0
        and seat.monthly_cost_usd > seat.viewer_downgrade_cost_usd
    ):
        sav_mo = round(seat.monthly_cost_usd - seat.viewer_downgrade_cost_usd, 2)
        return LicenseAuditDecision(
            seat_id=seat.seat_id,
            user_email=seat.user_email,
            saas_app=seat.saas_app,
            action="DOWNGRADE_TO_VIEWER",
            monthly_savings_usd=sav_mo,
            annualized_savings_usd=round(sav_mo * 12.0, 2),
            reason="Read-only user (0 writes in 30d) holding paid Creator/Admin seat",
        )

    return LicenseAuditDecision(
        seat_id=seat.seat_id,
        user_email=seat.user_email,
        saas_app=seat.saas_app,
        action="KEEP_ACTIVE",
        monthly_savings_usd=0.0,
        annualized_savings_usd=0.0,
        reason=(
            f"Active ({seat.writes_last_30d} writes, last login {seat.days_since_last_login}d)"
        ),
    )


def generate_synthetic_saas_seats(seed: int = 42, count: int = 120) -> list[SaasSeatAssignment]:
    """Generate realistic multi-app employee license utilization records."""
    rng = random.Random(seed)
    apps_pricing = [
        ("Figma", 45.0, 0.0),
        ("GitHub Enterprise", 21.0, 0.0),
        ("Salesforce", 150.0, 25.0),
        ("Datadog", 35.0, 0.0),
        ("Notion", 18.0, 0.0),
    ]
    seats: list[SaasSeatAssignment] = []

    for idx in range(count):
        app_name, pro_cost, viewer_cost = apps_pricing[idx % len(apps_pricing)]
        mod = idx % 5
        if mod == 0:
            days_idle, writes, tier, vip = rng.randint(50, 120), 0, "CREATOR_PRO", False
        elif mod == 1:
            days_idle, writes, tier, vip = rng.randint(2, 20), 0, "ADMIN_FULL", False
        elif mod == 2 and idx % 15 == 2:
            days_idle, writes, tier, vip = 95, 0, "ADMIN_FULL", True
        else:
            days_idle = rng.randint(0, 10)
            writes = rng.randint(5, 80)
            tier, vip = "CREATOR_PRO", False

        seats.append(
            SaasSeatAssignment(
                seat_id=f"SEAT-{seed}-{idx:04d}",
                user_email=f"emp{idx:04d}@synthetic-org.example",
                saas_app=app_name,  # type: ignore[arg-type]
                license_tier=tier,  # type: ignore[arg-type]
                monthly_cost_usd=pro_cost,
                viewer_downgrade_cost_usd=viewer_cost,
                days_since_last_login=days_idle,
                writes_last_30d=writes,
                is_executive_exempt=vip,
            )
        )
    return seats


def naive_auto_renew_all_seats_savings() -> float:
    """Naive IT baseline: auto-renews all allocated licenses without auditing activity."""
    return 0.0
