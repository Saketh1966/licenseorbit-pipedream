"""Benchmarks comparing LicenseOrbit SaaS optimization vs Naive blind renewal."""

from __future__ import annotations

import json
import time
from pathlib import Path

import matplotlib.pyplot as plt

from licenseorbit.pipedream_runner import (
    execute_pipedream_audit_locally,
    validate_pipedream_bundle,
)
from licenseorbit.saas_governor import (
    generate_synthetic_saas_seats,
    naive_auto_renew_all_seats_savings,
)
from licenseorbit.store import LicenseOrbitStore


def run_benchmarks() -> dict[str, object]:
    root = Path(__file__).resolve().parent.parent
    img_dir = root / "docs" / "images"
    img_dir.mkdir(parents=True, exist_ok=True)
    out_json = root / "benchmarks" / "benchmark_results.json"

    store = LicenseOrbitStore(":memory:")
    seats = generate_synthetic_saas_seats(seed=42, count=200)
    store.upsert_seats(seats)
    total_annual_spend = round(sum(s.monthly_cost_usd * 12.0 for s in seats), 2)

    t0 = time.perf_counter()
    summary = execute_pipedream_audit_locally(store, run_id="BM-PD-200")
    latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    naive_sav = naive_auto_renew_all_seats_savings()
    optimized_spend = round(total_annual_spend - summary.annualized_savings_usd, 2)
    reduction_pct = round((summary.annualized_savings_usd / total_annual_spend) * 100.0, 2)

    metrics = {
        "seats_audited": len(seats),
        "audit_latency_ms": latency_ms,
        "baseline_annual_saas_spend_usd": total_annual_spend,
        "optimized_annual_saas_spend_usd": optimized_spend,
        "annualized_savings_usd": summary.annualized_savings_usd,
        "saas_spend_reduction_pct": reduction_pct,
        "dormant_seats_reclaimed": summary.reclaimed_count,
        "read_only_seats_downgraded": summary.downgraded_count,
        "vip_seats_safely_preserved": summary.vip_exempted_count,
        "naive_auto_renew_savings_usd": naive_sav,
        "audit_chain_valid": summary.audit_chain_valid,
        "pipedream_bundle_valid": validate_pipedream_bundle(
            root / "automation/pipedream"
        ).is_valid_pipedream_bundle,
    }
    out_json.write_text(json.dumps(metrics, indent=2), encoding="utf-8")

    fig, ax = plt.subplots(figsize=(7.6, 4.3))
    cats = ["Naive Auto-Renewal\nAnnual SaaS Spend", "LicenseOrbit\nOptimized Annual Spend"]
    vals = [total_annual_spend, optimized_spend]
    bars = ax.bar(cats, vals, color=["#dc2626", "#059669"], width=0.45)
    ax.set_ylabel("Annual SaaS License Spend (USD)")
    ax.set_ylim(0, max(vals) * 1.2)
    ax.set_title(
        f"SaaS Spend Optimization Across {len(seats)} Seats ({reduction_pct}% Cost Reduction)"
    )
    ax.grid(axis="y", linestyle="--", alpha=0.4)
    for b, v in zip(bars, vals, strict=True):
        ax.text(
            b.get_x() + b.get_width() / 2,
            v + max(vals) * 0.02,
            f"${v:,.0f}",
            ha="center",
            fontsize=10,
            fontweight="bold",
        )
    plt.tight_layout()
    plt.savefig(img_dir / "saas_seat_savings.png", dpi=150)
    plt.close(fig)

    print(json.dumps(metrics, indent=2))
    return metrics


if __name__ == "__main__":
    run_benchmarks()
