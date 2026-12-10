"""Streamlit IT Ops dashboard for LicenseOrbit SaaS seat savings & exemptions."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from licenseorbit.config import get_settings
from licenseorbit.pipedream_runner import (
    execute_pipedream_audit_locally,
    validate_pipedream_bundle,
)
from licenseorbit.saas_governor import generate_synthetic_saas_seats
from licenseorbit.store import LicenseOrbitStore

st.set_page_config(page_title="LicenseOrbit | SaaS Governance & Pipedream", layout="wide")
st.title("LicenseOrbit — SaaS Seat Utilization & Pipedream Reclamation Console")

store = LicenseOrbitStore(get_settings().db_path)

with st.sidebar:
    if st.button("Seed 120 Enterprise SaaS Seats"):
        seats = generate_synthetic_saas_seats(seed=42, count=120)
        store.reset()
        store.upsert_seats(seats)
        st.success(f"Seeded {len(seats)} SaaS seat records.")

    v = validate_pipedream_bundle("automation/pipedream")
    st.subheader("Pipedream Bundle")
    st.write(f"`{v.workflow_name}` | Valid: {v.is_valid_pipedream_bundle}")

seats = store.list_seats()
if not seats:
    st.info("Click 'Seed 120 Enterprise SaaS Seats' in the sidebar to begin.")
else:
    if st.button("Run Pipedream License Reclamation Audit"):
        res = execute_pipedream_audit_locally(store, run_id="UI-PD-01")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Reclaimed Dormant Seats", res.reclaimed_count)
        c2.metric("Downgraded to Viewer", res.downgraded_count)
        c3.metric("Annualized Savings", f"${res.annualized_savings_usd:,.2f}/yr")
        c4.metric("VIP Exempt Preserved", res.vip_exempted_count)
        st.dataframe(pd.DataFrame([d.model_dump() for d in res.decisions]))

    st.subheader("Cryptographic Audit Chain")
    st.dataframe(pd.DataFrame(store.list_audit_events(limit=25)))
