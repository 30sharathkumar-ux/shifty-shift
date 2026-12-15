# Phase 13 completion report

14 December 2026 · Windows x64 · Python 3.12.16 · PostgreSQL 17.12 · Node 22.24.0 and 24.13.0

[Work-session and reporting rules](../PROFITABILITY.md) · [Implementation status](../IMPLEMENTATION_STATUS.md) · [Known issues](../KNOWN_ISSUES.md)

## Acceptance results

| Check | Observed result |
|---|---|
| Missing and zero denominators | A confirmed session with unknown hours and explicitly zero distance produced unavailable per-hour and per-kilometre rates. Equal session start and end failed validation. A correction to two hours and 3.125 km produced ₹110.01/hour and ₹70.40/km on ₹220.01. |
| Comparable windows and coverage | Two Kolkata dates with timed sessions in the 06:00–12:00 band and matching declared incentive conditions yielded ₹97.50 and ₹125.00 per hour in the API fixture. Moving one session into the afternoon or selecting a different incentive condition left just one eligible date and suppressed paired rates. The sample includes session/date counts, cost and denominator coverage, and the observed hourly range. |
| Shared costs and workspace isolation | Two synchronized attempts to assign the same ₹35.11 work cost produced one success and one 409. That cost was counted once. Removing the winning session returned the cost to the unallocated pool. Another worker could neither use that ledger item nor request the other worker's platform report. |
| Payout delay | Allocating an initial ₹100.01 installment did not produce a timing sample. After the later ₹110.00 completed the ₹210.01 expected payout, the reported delay was two calendar days past the due date. Earned amounts did not change with receipts. |
| Canonical compatibility | Session attribution and release left existing financial totals identical. Voiding an assigned earning removed it from profitability and made the affected rate unavailable. |
| Browser workflow | Chrome confirmed an untimed session, showed its hours and distance as unknown, and displayed the worker's overall rates as unavailable where input was missing. Two timed fictional platforms showed ₹100.00 and ₹150.00 per hour in their separate matched sample. The ₹35.11 shared expense remained unallocated. |

The comparison stays scoped to the signed-in worker. Platforms are shown in source-name order in history and in the worker's chosen order for the matched sample. The displayed range describes the recorded sessions. It does not infer a population confidence interval or rank platforms generally.

## Verification results and reproduction

| Check | Result |
|---|---|
| Backend with warnings as errors | 139 passed, 2 PostgreSQL-only skips in 125.93 seconds |
| Dedicated PostgreSQL | 60 passed in 155.56 seconds |
| SQLite and PostgreSQL schema | Revision 0011_work_sessions, no schema drift |
| Mobile and TypeScript | 32 mobile tests plus TypeScript on both Node runtimes |
| Expo web export and Chrome | 336 modules exported, browser workflow passed |
| Compile check and OpenAPI | Passed, 89 API paths |

From `backend`, use the project Python environment and a disposable database for the migration commands.

```powershell
python -m pytest -q -W error --tb=short tests/test_profitability.py tests/test_ledger_migration.py
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase13-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
```

A disposable PostgreSQL cluster ran on loopback port 55463. Each dedicated test creates and migrates its own database, compares its schema with ORM metadata, and drops it afterward. Start it in a fresh directory and use a separate shell for these commands.

```powershell
$pgData="$env:TEMP/shift-phase13-pg"
initdb -D $pgData -U phase13 -A trust -E UTF8
pg_ctl -D $pgData -o "-h 127.0.0.1 -p 55463 -c shared_buffers=16MB" -l "$env:TEMP/ss13-pg.log" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase13@127.0.0.1:55463/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py tests/test_reconciliation.py tests/test_trust_evidence.py tests/test_recorded_activity.py tests/test_settlements.py tests/test_profitability.py
pg_ctl -D $pgData -m fast -w stop
```

From `mobile`, run the tests and type check on both Node versions. Export with Node 22.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18736/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase13-web"
```

Chrome used a local demo database with two complete work dates and a third date with a ₹88.88 earning and unassigned ₹35.11 expense. On the first two days, the first platform had two-hour sessions with ₹220.01 earned and ₹20.01 assigned costs. The second platform had one-hour sessions with ₹150.00 earned and reviewed zero operating expenses. Both worked in the 06:00–12:00 band with standard conditions and no recorded incentives. On the third date the browser assigned the ₹88.88 earning to a session without hours or distance. It reviewed the matched sample and the unallocated cost total.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase13-browser.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18737"]'
$env:LLM_PROVIDER='deterministic_fallback'
$env:GMAIL_ENABLED='false'
$env:GEMINI_API_KEY=''
$env:OPENAI_API_KEY=''
python -m uvicorn app.main:app --host 127.0.0.1 --port 18736
# Second shell
python -m http.server 18737 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase13-web"
```

## Findings and changed files

- The initial backend regression caught different decimal strings for a zero-distance record on save and replay. The API now consistently returns three decimal places. The first TypeScript run flagged an uninitialized React ref, which now has an explicit initial value.
- Storage in `backend/app/models/{ledger,work_sessions_v1}.py` and `backend/alembic/versions/0011_work_sessions.py`. Routing in `backend/app/main.py` and `backend/app/api/routes/profitability.py`.
- Attribution, rate calculations and response types in `backend/app/services/profitability.py` and `backend/app/schemas/profitability.py`.
- Income workflow in `mobile/src/screens/{IncomeLedgerScreen,ProfitabilityPanel}.tsx`, `mobile/src/api/client.ts` and `mobile/src/types/api.ts`.
- Regression coverage in `backend/tests/{test_profitability,test_ledger_migration}.py` and `.github/workflows/ci.yml`.
- Updated README, data contracts, implementation status and known issues. Added the usage guide and this report.

Legacy historical rows remain unassigned until worker review. No continuous location or provider login is needed. Native Android runtime remains deferred under the storage blocker.
