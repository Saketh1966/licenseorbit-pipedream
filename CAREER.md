# Career & Interview Preparation — LicenseOrbit

## ATS-Friendly Resume Bullet Points

- Engineered **LicenseOrbit**, an IT Operations SaaS governance platform combining **Pipedream** polyglot workflows (`.workflow.yaml`, `@pipedream/platform` `.mjs` components, Python `handler(pd)`), Python 3.12, FastAPI, and SQLite WAL (**89%** total test coverage, **99–100%** on core engine/API/runner).
- Built dormant seat detection (`>= 45d` idle) and read-only Creator/Admin tier-downgrade logic across Figma, GitHub, Salesforce, Datadog, and Notion—cutting simulated SaaS spend by **24.54%** (**\$31,680/yr** saved across 200 seats in **6.44 ms**) vs. **\$0** naive renewals while protecting **14** executive exemptions.
- Implemented per-run deduplication (`60/60` skipped), constant-time `X-API-Key` authentication, and SHA-256 tamper-evident audit trails.

## 20 Technical Interview Questions & Answers

1. **How does LicenseOrbit distinguish zero-login dormancy from read-only license bloat?** Dormant users (`>= 45` days no login) lose the seat completely (`RECLAIM_SEAT`), whereas recent viewers with zero writes (`writes_last_30d == 0`) downgrade from `ADMIN_FULL`/`CREATOR_PRO` (`$150/mo`) to Viewer (`$25/mo`).
2. **Why enforce an executive VIP exemption (`is_executive_exempt`)?** C-suite or board observers occasionally skip logins for 90 days; blindly reclaiming their SSO/SaaS access causes severe operational friction.
3. **Why select Pipedream for IT Ops SaaS governance?** Pipedream lets engineers compose native Node.js `@pipedream/platform` components alongside Python handlers in a single scheduled YAML workflow with built-in OAuth secret storage.
4. **Why replace `TestMorph` with `LicenseOrbit`?** `Saketh1966/repomind` already addresses GitHub PR diffing and test generation; LicenseOrbit adds enterprise ITAM / SaaS FinOps breadth cleanly.
5. **What validates the polyglot Pipedream bundle locally?** `validate_pipedream_bundle` checks cron YAML syntax, ESM `defineComponent` / `async run` structure, and Python `def handler(pd)` presence.
6. **How is duplicate reclamation during cron retries prevented?** Persisted `seat_decisions` cache results per `(run_id, seat_id)`, skipping `60/60` replays cleanly.
7. **What proves audit log tamper resistance?** SHA-256 hash links detect silent SQL modification (`verify_audit_chain()` flips `False`).
8. **How is FastAPI write access guarded?** `hmac.compare_digest` check on `X-API-Key`.
9. **What were the measured benchmark savings?** `$31,680.00/yr` across 200 SaaS seats (`24.54%` reduction from `$129,120` to `$97,440`) in `6.44 ms`.
10. **How could SCIM / Okta offboarding complement LicenseOrbit?** Feeding `AccessWeave` Leaver events triggers immediate reclamation without waiting 45 days for inactivity thresholds.
11. **Why preserve `KEEP_ACTIVE` seats untouched?** Keeps engineering velocity frictionless for active writers (`writes_last_30d > 0`).
12. **What happens if `monthly_cost_usd == viewer_downgrade_cost_usd`?** Skips tier downgrade (`KEEP_ACTIVE`) cleanly so zero-dollar churn tickets aren't raised.
13. **How are Pipedream Cloud limitations disclosed cleanly?** Live `pipedream.com` cloud execution is marked unverified without cloud OAuth tokens while workflow components & local audit engine run natively.
14. **Could Slack interactive confirmation prompts fit before `RECLAIM_SEAT`?** Yes—inserting a 7-day opt-out notification step ("Reply Keep if you still need Figma Pro") before reclamation maximizes employee goodwill.
15. **What are trade-offs vs Zylo / Torii?** Dedicated commercial SaaS spend platforms provide pre-built accounting/SSO scrapers, whereas LicenseOrbit + Pipedream gives lightweight custom rule control over developer APIs.
16. **How is `api.py` coverage `100%`?** Tests validate `/health`, `/pipedream/validate`, unauthorized `401`, `/seed`, `/licenses/audit`, and `/audit`.
17. **Why compute both `monthly_savings_usd` and `annualized_savings_usd`?** IT procurement negotiates annual true-up renewals (`12x`), making annualized ROI essential for renewal negotiations.
18. **Why pass `dormancy_days_threshold` as runtime config?** Different tools tolerate different idle windows (e.g., 30 days for expensive Salesforce seats vs 60 days for occasional Miro/Figma reviewers).
19. **How does the Streamlit dashboard help IT Admins?** Visualizes top reclaimable seats, downgraded Viewer tiers, and protected VIP exemptions immediately.
20. **How does WAL mode protect SQLite during audits?** Allows concurrent UI reads alongside API audit writes cleanly.
