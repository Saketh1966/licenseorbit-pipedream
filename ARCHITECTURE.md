# Architecture — LicenseOrbit

```mermaid
flowchart TB
    PD["Pipedream Workflow\n(dormant_seat_reclamation.workflow.yaml + .mjs + .py)"]
    API["FastAPI Gateway (X-API-Key Protected)"]
    GOV["SaaS Seat Utilization & VIP Guardrail Engine"]
    DB[("SQLite WAL Ledger\nSaaS Seats + Decisions + SHA-256 Chain")]

    PD --> API --> GOV --> DB
```
