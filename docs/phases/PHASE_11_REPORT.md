# Phase 11 completion report

14 December 2026 · Windows x64 · Python 3.12.16 · PostgreSQL 17.12 · Node 22.24.0 and 24.13.0

[Accounting and API guide](../RECORDED_ACTIVITY.md) · [Implementation status](../IMPLEMENTATION_STATUS.md) · [Known issues](../KNOWN_ISSUES.md)

## Acceptance results

The fictional fixture has ₹1,500.01 base earnings, ₹200.00 in incentives, ₹99.99 in tips, ₹100.00 in platform deductions, one ₹1,700.00 deposit, ₹400.00 in separately recorded work expenses and ₹300.00 in household spending.

| Measure | Observed |
|---|---:|
| Earned income | ₹1,800.00 |
| Received cash | ₹1,700.00 |
| Recorded work costs | ₹500.00 |
| Net work earnings | ₹1,300.00 |
| Personal spending | ₹300.00 |
| Remaining recorded cash | ₹1,000.00 |

- Before a receipt arrived, the scheduled payout left received cash and remaining recorded cash unknown. Three notifications for the ₹1,700 deposit created one canonical receipt. Allocating ₹600.01 against its earning left all six measures identical.
- A Kolkata midnight boundary, a receipt with different occurrence and arrival dates, a foreign-currency cost and a hypothetical earning were tested. A period with earnings and no recorded work costs returned unknown for work costs and net work earnings.
- Refunds, reversals and loan movements affected only the signed cash calculation. Internal transfers, unconfirmed credits and voided expenses had no effect. A second worker's records remained separate.
- Chrome showed all six fixture amounts. Selecting Remaining recorded cash showed the contributing entries, including the negative cost contributions, and opened their source evidence. Selecting Recorded work costs showed the deduction and separate expenses. Applying an empty period showed Unknown and an empty contribution list.

Home uses the latest 30 inclusive India-time dates. Both API views use the same contribution rules. Existing summary, planning, and export endpoints retain their prior contracts. The Phase 11 queries use the existing canonical and evidence records. The schema stays at `0009_trust_evidence`.

## Verification results and commands

| Check | Result |
|---|---|
| Focused financial regression | 11 passed |
| Complete backend with warnings as errors | 130 passed, 2 PostgreSQL-only skips in 109.91 seconds |
| Dedicated PostgreSQL with warnings as errors | 51 passed in 128.96 seconds |
| SQLite and PostgreSQL | Migration 0009_trust_evidence, no schema drift |
| Mobile | 32 passed under each Node runtime |
| TypeScript | Passed under each Node runtime |
| Expo web export and Chrome | Passed |
| Compile check and OpenAPI generation | Passed, 77 API paths |

From `backend` with its Python environment activated, use a fresh SQLite file for the migration check.

```powershell
python -m pytest -q -W error --tb=short tests/test_recorded_activity.py tests/test_financial_engine.py
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase11-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
```

The PostgreSQL tests used a disposable loopback-only cluster at port 55461. The test fixture creates an independent database, upgrades and compares it to metadata, then drops it per test. Run these in a separate shell with no alternate `DATABASE_URL` export. Use a clean directory.

```powershell
$pgData="$env:TEMP/shift-phase11-pg"
initdb -D $pgData -U phase11 -A trust -E UTF8
pg_ctl -D $pgData -o "-h 127.0.0.1 -p 55461 -c shared_buffers=16MB" -l "$env:TEMP/ss11-pg.log" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase11@127.0.0.1:55461/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py tests/test_reconciliation.py tests/test_trust_evidence.py tests/test_recorded_activity.py
pg_ctl -D $pgData -m fast -w stop
```

From `mobile`, run the parser, sharing and other mobile checks and TypeScript on each supported test runtime. Exported web with Node 22 bundled 334 modules.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18732/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase11-web"
```

The Chrome check used the exported web page with a fresh synthetic SQLite demo fixture. The fixture inserted the specified earning and expenses through the canonical posting service and approved the receipt through Inbox. All four postings were dated on the current India-time day so they appeared in Home's 30-day view. The browser used the two local servers below. Environment values apply to the API shell only.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase11-browser.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18733"]'
$env:LLM_PROVIDER='deterministic_fallback'
$env:GMAIL_ENABLED='false'
$env:GEMINI_API_KEY=''
$env:OPENAI_API_KEY=''
python -m uvicorn app.main:app --host 127.0.0.1 --port 18732
# Second shell
python -m http.server 18733 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase11-web"
```

## Findings during verification

- The initial TypeScript run flagged one existing client call after the query helper was extended. The call now spreads its pagination properties into the query and both runtime checks pass.
- The first PostgreSQL run caught a timezone-dependent test fixture. Replacing an hour on a returned timestamp expressed in the server timezone did not reliably represent the target UTC instant. The test now specifies the receipt's UTC instant explicitly.
- The initial browser seed omitted mandatory currency and provenance fields. The successful browser check used explicitly typed, fully specified fixture records.

## Changed files

- Backend accounting, response types and routes in `backend/app/services/financial_engine.py`, `backend/app/schemas/financial_summary.py` and `backend/app/api/routes/summary.py`.
- Home, navigation and ledger drill-down in `mobile/App.tsx`, `mobile/src/screens/{HomeScreen,IncomeLedgerScreen,LedgerEvidence,RecordedActivity}.tsx`, `mobile/src/types/api.ts` and `mobile/src/api/client.ts`.
- Regression coverage in `backend/tests/test_recorded_activity.py` and the PostgreSQL CI test list in `.github/workflows/ci.yml`.
- Updated README, status, known issues, data contracts and the recorded activity guide.

Completeness remains based on available records. Native Android verification remains deferred under the emulator storage blocker.
