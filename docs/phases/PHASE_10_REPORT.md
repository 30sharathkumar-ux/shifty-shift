# Phase 10 completion report

14 December 2026 · Windows x64 · Python 3.12.16 · PostgreSQL 17.12 · Node 22.24.0 and 24.13.0

[TrustLedger usage and retention](../TRUST_LEDGER.md) · [Accounting contracts](../data-contracts.md) · [Known issues](../KNOWN_ISSUES.md)

## Acceptance

| Check | Result |
|---|---|
| Trace imported amounts | The typed details API returned ₹325.51 from a selected alert and exact CSV gross, tips, deductions and recorded amount. The views omitted source references and notes. Canonical records predating saved observations have a historical ledger trace. |
| Distinguish synthetic records | A fixture with its stored mode set to live still appeared as synthetic in both the listing and details. Details retained the old value separately. |
| Prevent unauthorized verification | Public earning and expense writes rejected partner claims. The alert remained imported and had unverified-alert source trust after confirmation and correction. |
| Correct an observation | Reclassifying the ₹325.51 work expense as an internal transfer reduced recorded work costs by ₹325.51 and retained the amount. The original posting became voided. Both transactions retained the link to the evidence and the history recorded the change. |
| Enforce worker ownership | A second worker received 404 for detail and evidence removal. The owner could remove details after revocation. |
| Enforce retention and retries | Expired fields were hidden before cleanup. The sweep erased optional details and rejected an expired pending candidate. A repeated selection reused its rejected candidate. Retrying owner removal returned 204 and created one audit event, with identical ledger totals before and after. |
| Preserve historical totals | Managed and local SQLite upgrades preserved existing candidates, extraction snapshots, evidence, historical projections and summary snapshots. |

## Verification commands and results

Run from `backend` with the virtual environment activated. The full suite passed **127 tests**, with **2 PostgreSQL-only skips**, in 108.70 seconds. The schema check reported only `0009_trust_evidence` at head, with no new upgrade operations. Compile checks and the 75-path OpenAPI generation passed.

```powershell
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase10-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
```

The dedicated PostgreSQL run passed **48 tests** in 114.95 seconds. Its fixtures create an isolated database per test, run the full migration and metadata check, and drop it after the test. The cluster used only loopback, port 55460 and 16 MB shared buffers. Use a fresh directory and keep trust authentication strictly local to disposable tests.

```powershell
$pgData="$env:TEMP/shift-phase10-pg"
initdb -D $pgData -U phase10 -A trust -E UTF8
pg_ctl -D $pgData -o "-h 127.0.0.1 -p 55460 -c shared_buffers=16MB" -l "$env:TEMP/ss10-pg.log" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase10@127.0.0.1:55460/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py tests/test_reconciliation.py tests/test_trust_evidence.py
pg_ctl -D $pgData -m fast -w stop
```

From `mobile`, **32 tests passed** and TypeScript passed on each Node version. The Node 22 web export passed with 333 modules.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18730/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase10-web"
```

Use a fresh demo database and serve the web export locally for browser verification. Run these commands in separate backend shells.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase10-browser-final.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18731"]'
$env:LLM_PROVIDER="deterministic_fallback"
$env:GMAIL_ENABLED="false"
$env:GEMINI_API_KEY=""
$env:OPENAI_API_KEY=""
python -m uvicorn app.main:app --host 127.0.0.1 --port 18730
# Second shell
python -m http.server 18731 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase10-web"
```

Headless Chrome passed this workflow on the exported build. To reproduce it, open Chrome at port 18731. Start the demo, go to **Income → Inbox**, connect the fictional source and wait until **Sync sample** is enabled. Preview and queue `Fuel paid INR 325.51 on 2026-12-13 ref FUEL-3217` using the selected SMS input. Confirm it, open **Overview → Review ledger evidence**, and inspect the ₹325.51 transaction. Correct it to **internal transfer**, then remove the optional source details and inspect the new audit event. The browser verified that the corrected event stayed posted after removal.

## Findings and files

- The initial SQLite check caught a type mismatch in the migration's timestamp declaration. The new column uses the database dialect's timestamp type. The seeded test also now flushes the transaction ID and confirmed state together.
- The first browser script continued before demo consent was connected. The retry waits for a usable connection.
- The replacement stays selected after a posted correction so that a subsequent refresh or removal targets the current transaction.

| Area | Changed files |
|---|---|
| Migration and retention | `backend/alembic/versions/0009_trust_evidence.py`, `backend/app/models/{ledger,evidence_v1}.py`, `backend/app/main.py` |
| APIs and trust | `backend/app/api/routes/ledger.py`, `backend/app/schemas/{ledger,earning,expense,trust_evidence}.py`, `backend/app/services/{trust_evidence,ledger,inbox,reconciliation,matching,csv_import,seed_profiles}.py` |
| Income Ledger | `mobile/src/screens/{IncomeLedgerScreen,LedgerEvidence}.tsx`, `mobile/src/types/api.ts`, `mobile/src/api/client.ts` |
| Regression checks | `backend/tests/{test_trust_evidence,test_ledger_migration}.py`, `.github/workflows/ci.yml` |
| Documentation | TrustLedger guide, this report, README, implementation status, known issues, data contracts and Inbox |

Native Android runtime remains deferred under the storage blocker. Current provider integrations remain mocked or simulated. The local verification covers evidence removal from active database fields. Existing backups, logs and provider copies require their own retention controls.
