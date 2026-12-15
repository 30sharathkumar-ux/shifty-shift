# Phase 14 completion report

14 December 2026 · Windows x64 · Python 3.12.16 · PostgreSQL 17.12 · Node 22.24.0 and 24.13.0

[GigFinder comparison and API](../GIGFINDER.md) · [Implementation status](../IMPLEMENTATION_STATUS.md) · [Known issues](../KNOWN_ISSUES.md)

## Acceptance

| Case | Observed result |
|---|---|
| Higher gross yields a lower hourly result | Fictional route A showed ₹900.00 gross, ₹690.00 net, 150 minutes, and ₹276.00 per hour. Route B showed ₹750.00 gross, ₹660.00 net, 90 minutes, and ₹440.00 per hour. Route A's unconfirmed ₹100.00 bonus stayed out of the calculation. |
| Stale, restricted and incomplete offers | Expiry invalidated the projected rate at the exact boundary. The expired fixture showed its source and expiry. Missing waiting time or costs withheld the corresponding projected result. Restricted switching withheld net and hourly values. |
| Working conditions | Tests withheld projected returns for hazardous, excessive-hours, unsafe-speed and unknown conditions. The unsafe example omitted pay and time figures in Chrome. |
| History and authorization | Recorded history returned the signed-in worker's Phase 13 rates and session counts. A production-style session with mocked identity and no approved offer access fell back to history without simulator rows. |
| Read-only and privacy contract | The endpoint accepted the view filter, rejected a coordinate parameter and rejected a POST with an acceptance action. The local implementation uses an in-process provider with no device or external service input. |

## Verified checks

| Check | Result |
|---|---|
| Full backend with warnings as errors | 146 passed, 2 PostgreSQL-only skips in 413.55 seconds |
| Focused offer and production-style authentication | 8 passed |
| Dedicated PostgreSQL with warnings as errors | 60 passed in 528.58 seconds |
| SQLite and PostgreSQL migration and schema checks | Head 0011_work_sessions, no schema drift |
| Mobile and TypeScript | 33 mobile tests and TypeScript passed on both Node runtimes |
| Expo web export | Passed, 338 modules |
| Chrome | Historical, simulator, restrictions, missing-data and expiry workflows passed |
| Compilation and OpenAPI generation | Passed, 90 API paths |

## Test commands

The focused offer and production-style authentication checks passed all 8 tests. From `backend` with the project Python environment activated:

```powershell
python -m pytest -q -W error --tb=short tests/test_opportunities.py tests/test_auth_security.py::test_production_auth0_exchange_and_isolation
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase14-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
```

PostgreSQL was a disposable cluster on loopback port 55464. The dedicated tests create and migrate an isolated database per test and compare metadata before using it. Run in a separate shell with a fresh test directory.

```powershell
$pgData="$env:TEMP/shift-phase14-pg"
initdb -D $pgData -U phase14 -A trust -E UTF8
pg_ctl -D $pgData -o "-h 127.0.0.1 -p 55464 -c shared_buffers=16MB" -l "$env:TEMP/ss14-pg.log" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase14@127.0.0.1:55464/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py tests/test_reconciliation.py tests/test_trust_evidence.py tests/test_recorded_activity.py tests/test_settlements.py tests/test_profitability.py
pg_ctl -D $pgData -m fast -w stop
```

From `mobile`, test with Node 22 and 24 and use Node 22 for the Expo web export.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18738/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase14-web"
```

Chrome used the exported build and a fresh synthetic SQLite fixture database with Phase 13 sessions. Start the API and web server in separate shells. The settings apply to the API shell.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase14-browser.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18739"]'
$env:LLM_PROVIDER='deterministic_fallback'
$env:GMAIL_ENABLED='false'
$env:GEMINI_API_KEY=''
$env:OPENAI_API_KEY=''
python -m uvicorn app.main:app --host 127.0.0.1 --port 18738
# Second shell
python -m http.server 18739 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase14-web"
```

In **Plan → This Week → GigFinder**, open **Historical estimates** and verify the recorded hourly figure and history label. Then open **Simulated offers** and inspect both net hourly rates, missing-input messages, expiry, switching restriction and unsafe exclusion. Both browser views passed. An additional browser check shortened one fictional listing's expiry to eight seconds in the test response. The open card changed to expired and withheld its projected net hourly rate without a page reload.

## Findings and files

- The first focused run expected an extra HTTP cache directive even though the existing API middleware enforces `Cache-Control: no-store`. The route now uses the common policy. The fallback test now uses the production-style identity fixture because turning demo access off invalidates local demo sessions.
- The provider-neutral read contract and simulator are in `backend/app/integrations/opportunities.py`. The route, schemas and projection are in `backend/app/api/routes/opportunities.py`, `backend/app/schemas/opportunities.py` and `backend/app/services/opportunities.py`. Route registration is in `backend/app/main.py`.
- GigFinder is mounted through `mobile/App.tsx` and `mobile/src/screens/PlanScreen.tsx`. Its view and expiry helper are in `mobile/src/screens/OpportunityPanel.tsx` and `mobile/src/opportunities.ts`, with typed API support.
- Regression coverage is in `backend/tests/test_opportunities.py`, `backend/tests/test_auth_security.py` and `mobile/tests/opportunities.test.mjs`. The mobile test script includes the new case.
- README, implementation status, known issues and the GigFinder guide document the boundary. No schema changes were needed for the read-only feature.

Live partner verification remains pending. The simulator uses short fictional offers with explicit conditions. Native Android runtime remains deferred under the emulator storage blocker.
