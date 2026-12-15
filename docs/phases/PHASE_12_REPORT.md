# Phase 12 completion report

14 December 2026 · Windows x64 · Python 3.12.16 · PostgreSQL 17.12 · Node 22.24.0 and 24.13.0

[Settlement workflow and contracts](../SETTLEMENTS.md) · [Implementation status](../IMPLEMENTATION_STATUS.md) · [Known issues](../KNOWN_ISSUES.md)

## Acceptance

| Scenario | Result |
|---|---|
| Expected ₹3,200.00 and received ₹2,800.00 | ₹400.00 remained outstanding. The settlement showed the due day, receipt date, payment state and as-of date. |
| Partial receipts and correction | A later ₹300.00 receipt reduced the difference to ₹100.00. A worker-approved expectation of ₹3,100.00 yielded ₹0.00 and the adjusted state. Original terms stayed in history. |
| Calendar boundary | Pending and partially received remain valid through the due date in Kolkata. After that day, the outstanding record becomes overdue. |
| Reversals and concurrency | A fully reversed receipt showed zero net received. Excess receipt and reversal allocations failed. Two concurrent attempts to apply the same debit reversal produced one success and one conflict. |
| Component evidence | Two retained statements provided a ₹50.00 deduction increase and a ₹50.00 incentive decrease. Removing revised evidence hid the comparisons. A correction statement did not create another earning. |
| Complaint draft | The owner previewed the factual amounts and timing, confirmed the draft, and received a durable ticket with linked evidence and the official platform-worker-app support route. A stale preview failed. An identical retry reused the same draft. Another worker could not access it. |
| Accounting compatibility | Recording expectations, linking partial receipts, and correcting settlement terms left existing earnings summaries unchanged. Receipts still use the canonical ledger and Phase 09 allocations. |

## Verification results and commands

| Check | Result |
|---|---|
| Complete backend with warnings treated as errors | 135 passed, 2 PostgreSQL-only skips in 106.17 seconds |
| Dedicated PostgreSQL with warnings treated as errors | 56 passed in 142.53 seconds, followed by a 5-test settlement rerun after adding the persisted grievance evidence view |
| SQLite and PostgreSQL | Revision 0010_settlements, no schema drift |
| Mobile and TypeScript | 32 tests and TypeScript passed on each Node runtime |
| Expo web export and Chrome | Passed, 335 modules. The Chrome check verified partial receipts, the corrected settlement and the saved grievance evidence. |
| Compilation and OpenAPI generation | Passed, 83 API paths |

From `backend` with its Python environment activated, use a fresh SQLite database for the schema check.

```powershell
python -m pytest -q -W error --tb=short tests/test_settlements.py tests/test_ledger_migration.py
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase12-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
```

The PostgreSQL test cluster listened only on loopback at port 55462. Tests create an isolated database, migrate and check its schema, then drop it. Run in a separate shell with an unused directory.

```powershell
$pgData="$env:TEMP/shift-phase12-pg"
initdb -D $pgData -U phase12 -A trust -E UTF8
pg_ctl -D $pgData -o "-h 127.0.0.1 -p 55462 -c shared_buffers=16MB" -l "$env:TEMP/ss12-pg.log" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase12@127.0.0.1:55462/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py tests/test_reconciliation.py tests/test_trust_evidence.py tests/test_recorded_activity.py tests/test_settlements.py
python -m pytest -q -W error --tb=short tests/test_settlements.py
pg_ctl -D $pgData -m fast -w stop
```

From `mobile`, run the following with Node 22 and 24. Use Node 22 for the web export.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18734/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase12-web"
```

For Chrome, use a disposable demo database with a ₹3,200.00 posted earning and two posted, separate fictional receipts for ₹2,800.00 and ₹300.00. Start the API and web server in separate shells.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase12-browser-final.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18735"]'
$env:LLM_PROVIDER='deterministic_fallback'
$env:GMAIL_ENABLED='false'
$env:GEMINI_API_KEY=''
$env:OPENAI_API_KEY=''
python -m uvicorn app.main:app --host 127.0.0.1 --port 18734
# Second shell
python -m http.server 18735 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase12-web"
```

Open **Income → Overview → Review settlements**. Track the earning with a due date on the next Kolkata day. Link the ₹2,800.00 receipt, review the draft and confirm it. Link the ₹300.00 receipt and correct the expected amount to ₹3,100.00. Open **Profile → Help & Support** to see the saved grievance draft, source record identifiers and authorized contact. The final Chrome check confirmed the adjusted ₹0.00 difference from a fresh browser session.

## Findings and changed files

- The initial settlement insert lacked the explicit UUID required by the scoped table. Warnings-as-errors caught the omission. Creation now assigns the ID before flush.
- The initial Chrome locator reached the earnings option during the screen transition. The next attempt verified creation and saved the draft, then reached the next link action while Grievances was refreshing. The success message now appears after that refresh.
- Storage and migration in `backend/app/models/{ledger,settlements_v1}.py`, `backend/alembic/versions/0010_settlements.py` and `backend/app/main.py`.
- Backend workflow in `backend/app/api/routes/{settlements,ledger}.py`, `backend/app/services/{settlements,reconciliation,trust_bundle}.py` and `backend/app/schemas/{settlements,safety,jobs}.py`.
- UI and typed client in `mobile/src/screens/{SettlementPanel,IncomeLedgerScreen,ProfileScreen}.tsx`, `mobile/src/api/client.ts` and `mobile/src/types/api.ts`.
- Regression coverage in `backend/tests/{test_settlements,test_ledger_migration}.py` and `.github/workflows/ci.yml`.
- Updated the README, implementation status, known issues and data contracts. Added this report and the settlements guide.

Provider schedule verification remains outside the local fixture. Grievance drafts stay local until the worker chooses to contact the platform. Native Android runtime remains deferred under the storage blocker.
