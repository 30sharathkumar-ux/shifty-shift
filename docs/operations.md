# ShiftShield Production Deployment & Operations Runbook (Phase 29)

## 1. Process Topology & Feature Flag Defaults

ShiftShield separates HTTP serving, schema migration, and background scheduling/ingestion:

1. **Migration Job (`migrate`)**: Run `alembic upgrade head` once per deployment before rolling API or worker replicas.
2. **API Service (`api`)**: Runs `uvicorn app.main:app` with `ENABLE_BACKGROUND_SCHEDULER=false` when the dedicated worker process is active (or relies on durable DB leases via `scheduler_leases` if single-container staging such as Railway is used).
3. **Background Worker (`worker`)**: Runs `python -m app.worker` executing leased `dispatch_durable_briefing_sweep`, `prune_expired`, and queue draining (`drain`).

**Required Default Feature Flags (until G4–G6 sign-off):**
- `GMAIL_ENABLED=false`
- `PAYOUT_PROVIDER_MODE=sandbox`
- `LIVE_LENDING_ENABLED=false`
- Serve synthetic sandbox (`DEMO_ENABLED=true` on staging only; disable demo seed routes before real production multi-tenant deployment).

## 2. Health, Readiness & Redacted Observability

- **Liveness / Readiness:** `GET /api/v1/health` returns DB connectivity and scheduler state without exposing secrets.
- **Metrics (Authenticated):** `GET /api/v1/health/metrics` reports `ingestion_jobs_pending`, `reconciliation_backlog`, `mcp_errors_24h`, `notifications_delivered`, and `scheduler_lease_status` with zero raw SMS/email content or credentials.

## 3. PostgreSQL Backup, Restore & Migration Drill Runbook

```bash
# Backup (logical snapshot before schema upgrades)
pg_dump "$DATABASE_URL" --format=custom --no-owner -f shiftshield_pre_upgrade.dump

# Migration & Verification
alembic upgrade head
alembic check

# Restore verification into an isolated staging database
pg_restore --clean --if-exists --no-owner --dbname="$STAGING_RESTORE_URL" shiftshield_pre_upgrade.dump
```

- **Rollback Policy:** Ledger tables follow a forward-only integrity policy once canonical records exist (`test_ledger_migration.py`). Prefer backup restore + forward-fix migrations over destructive schema downgrades.

## 4. Incident & Security Response

- **Suspicious token/session compromise:** Revoke active worker sessions (`DELETE /api/v1/auth/sessions/{id}`) and rotate `SECRET_KEY` / OAuth client credentials in the secret manager.
- **MCP/AI anomaly:** Disable LLM key (`GEMINI_API_KEY=""`) to drop cleanly back to `deterministic_fallback`; read-only MCP allowlists remain enforced.
- **G4–G6 Deployment Reminder:** Deploy staging synthetic sandbox first; live external connectors and partner payouts remain OFF until signed off per `docs/security-and-privacy.md`.
