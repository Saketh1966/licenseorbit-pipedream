# Security & Governance Controls — LicenseOrbit

| Control | Implementation | Verification Status |
| :--- | :--- | :--- |
| API Authentication | Constant-time `hmac.compare_digest` check against `X-API-Key` | Verified (`401` on unauthorized `/seed`) |
| Executive VIP Safeguard | `is_executive_exempt=True` overrides dormancy checks preventing board/exec lockouts | Verified (`14` VIPs preserved in benchmark) |
| Per-Run Idempotency | Run keys (`run_id:seat_id`) skip repeated webhook/cron retries cleanly | Verified (`60/60` skipped) |
| Tamper-Evident Audit | SHA-256 chain fails immediately on silent SQLite changes | Verified |
