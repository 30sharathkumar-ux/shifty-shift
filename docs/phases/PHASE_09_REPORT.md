# Phase 09 completion report

14 December 2026 · Windows x64 · Python 3.12.16 · PostgreSQL 17.12 · Node 22.24.0 and 24.13.0

**Implemented and verified locally with synthetic records.** [Reconciliation and API guide](../RECONCILIATION.md) · [Accounting contract](../data-contracts.md) · [Known issues](../KNOWN_ISSUES.md)

## Acceptance checks

| Scenario | Observed outcome |
|---|---|
| Three ₹850 notifications | Three synchronized confirmations with the same scoped reference, including a case variant, produced one posted ₹850.00 receipt with three evidence records. Replaying each confirmation preserved its transaction ID. |
| Independent source formats | A queued bank statement, a selected message and a sanitized SMS produced one receipt after two explicit links. Plain confirmations of the two uncertain candidates returned 409. |
| Distinct ₹850 credits | Different supplied references remained separate. The same reference on another masked account remained separate. An ₹850.01 collision could not be linked to the ₹850.00 posting. Another worker could neither see nor resolve the conflict. |
| Ambiguity and reversibility | A reference-free candidate had two possible targets. Link, move, split and merge preserved identity history. Two equal expense observations produced one projection, then two after split and one after merge. Correcting a standalone expense to an internal transfer removed its expense projection. Restore reinstated the expense. |
| Retries and concurrent writes | An identical decision key and body replayed the same change. A changed payload or stale revision failed. Two simultaneous ₹600 allocation attempts against one ₹850 earning yielded one success and one 409. Independent sessions ran these checks on SQLite and PostgreSQL. |
| Economic treatment | Refund, reversal and transfer events created zero earnings, expenses or payout receipts. Receipt matching and allocations left existing net earnings unchanged. No implicit reversal of a different historical event. |
| Multiple settlements | ₹750.01 and ₹200.00 net earnings were covered with ₹600.00 and ₹350.01 receipts using three allocations. Overruns by ₹0.01 on either side, excessive precision, numeric JSON and refund allocation were rejected. Allocated earnings could be deleted only after release. |
| CSV and consent | A supplied reference after an identical fingerprint-only import required Inbox comparison. Immediate commit was blocked. Linking preserved one earning. Revocation blocked a subsequent split. |
| Historical totals | Managed and unversioned SQLite upgrades preserved all 14 historical earnings and expenses, four worker/period summary snapshots and their canonical projections. Additional upgrades preserved an existing confirmed Phase 08 observation, extraction, evidence and transaction. An older posting cannot be split twice after its first new link. |

The ledger is still the sole posting authority. An attached observation adds no compatibility row. Worker serialization covers lookup, including an initially empty candidate block, confirmation, resolution, direct CSV commit and projection voiding. The existing candidate compare-and-set remains. Allocation limits and write decisions are rechecked on the server. The [decision model](../../backend/app/models/reconciliation_v1.py) maintains worker-scoped revisions and relational ownership.

## Benchmark

[Generator and scoring harness](../../backend/scripts/evaluate_reconciliation.py) · [Recorded results](../fixtures/reconciliation-v1-results.json)

Nineteen labeled templates each generated 100 pair variants. The scorer saw 500 same-event pairs and 1,400 independent pairs. Scenarios include reused references, account collisions, altered components, distinct earning sources, hidden references, delayed alerts and overlapping amounts across economic types.

| Result | Pairs | Interpretation |
|---|---:|---|
| Exact | 100 | All were true matches. Observed automatic precision 100%, recall 20%. |
| Review | 400 | 300 true pairs and 100 unrelated same-day observations require a decision. |
| Collision | 500 | All incompatible. Linking disabled. |
| Blocked | 900 | 800 independent pairs excluded. 100 true pairs missing references and separated by three days were missed. |

The exact and manual options together covered 400/500 true pairs (80%). This measures whether the correct option was offered. It assumes no particular worker decision. One warm-up batch was discarded. The final median across ten 1,900-pair batches was **24.497 ms**. A prior run measured 3.097 ms with the same counts. Host load and timing varied. This measures in-memory Python scoring only. Database retrieval, contention and UI time are excluded. These repeated fixtures cannot estimate real-world error rates. No record-linkage dependency was added.

## Reproduction and results

PowerShell commands below use an activated backend virtual environment, existing mobile dependencies and disposable databases. Use separate shells for default and PostgreSQL tests. The PostgreSQL test fixture creates, migrates, schema-checks and drops one isolated database per test.

From `backend` with no `SHIFT_TEST_POSTGRES` set, the full run passed **123 tests**, with **2 PostgreSQL-only skips** in 90.35 seconds. The focused run passed **15 tests**. SQLite reported only `0008_reconciliation` at head and no new upgrade operations. Compilation and OpenAPI generation passed with 73 paths.

```powershell
python -m pytest -q -W error --tb=short tests/test_reconciliation.py tests/test_ledger_migration.py
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase09-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
python -m scripts.evaluate_reconciliation
```

The disposable PostgreSQL cluster was bound to loopback on port 55459 with 16 MB shared buffers. The dedicated run passed **44 tests** in 98.73 seconds including both PostgreSQL-specific tests. Migration and schema checks passed on each database. The following setup is for an isolated local test machine with PostgreSQL binaries on PATH and an unused data directory. Never use trust authentication for a shared or exposed database.

```powershell
$pgData="$env:TEMP/shift-phase09-pg"
initdb -D $pgData -U phase09 -A trust -E UTF8
pg_ctl -D $pgData -l "$env:TEMP/ss09-pg.log" -o "-h 127.0.0.1 -p 55459 -c shared_buffers=16MB" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase09@127.0.0.1:55459/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py tests/test_reconciliation.py
pg_ctl -D $pgData -m fast -w stop
```

From `mobile` with each named Node version, **32 tests passed** and TypeScript passed. The Node 22 Expo web export succeeded with 332 modules.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18728/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase09-web"
```

For the Chrome check, run the following in two shells from `backend` using an unused SQLite file. The completed test services and temporary PostgreSQL server were stopped after verification.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase09-browser-final.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18729"]'
$env:LLM_PROVIDER="deterministic_fallback"
$env:GMAIL_ENABLED="false"
$env:GEMINI_API_KEY=""
$env:OPENAI_API_KEY=""
python -m uvicorn app.main:app --host 127.0.0.1 --port 18728
# Second shell
python -m http.server 18729 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase09-web"
```

Headless Chrome via the existing Playwright harness opened the exported app, started the demo, connected a fictional source and previewed two selected payout messages for ₹850.00 on 12 December 2026. The local privacy filter withheld both reference strings. The second confirmation required comparison. Linking, splitting and re-merging left two observations on one receipt. Allocating ₹600.01 to a demo earning and releasing it produced six decisions in order, ending with ₹0.00. The final run also verified the missing-reference label.

## Findings during verification

- An early focused test failed when restoring a deliberately split expense because the ordinary duplicate guard blocked restoration. An explicit restore now reinstates the original purpose. New classifications still check for potential duplicates. Both final suites passed.
- An older candidate-backed posting could be mistaken for a direct legacy entry after its first link. New attachments record whether the target had independent projection history. A dedicated regression verifies that a second split is blocked.
- A repeat web export encountered Windows EBUSY while the test server held the output directory open. Stopping the test server allowed the clean export and fresh browser run to pass.

## Changes and limits

- Storage and startup in `backend/alembic/versions/0008_reconciliation.py`, `backend/app/main.py` and `backend/app/models/{ledger,reconciliation_v1}.py`.
- Contracts, scoring and writes in `backend/app/api/routes/ledger.py`, `backend/app/schemas/{csv_import,reconciliation}.py` and `backend/app/services/{csv_import,inbox,ledger,matching,reconciliation,selections}.py`.
- Review controls in `mobile/src/api/client.ts`, `mobile/src/types/api.ts`, `mobile/src/ingestion/reconciliation.ts` and `mobile/src/screens/{BankInbox,ExtractionReview,InboxPanel,IncomeLedgerScreen,ReconciliationPanel}.tsx`.
- Verification in `backend/tests/test_{ledger_migration,reconciliation}.py`, `backend/scripts/evaluate_reconciliation.py`, `mobile/tests/reconciliation.test.mjs`, `mobile/package.json`, `.github/workflows/ci.yml` and the benchmark JSON.
- Updated README, implementation status, known issues, Inbox and data contracts. Added this report and the reconciliation guide.

Native Android was deferred under the existing storage blocker. Gmail, OCR and AA remain mocked or simulated. No production provider integration, retroactive mass merge, automated settlement matching or later roadmap phase was attempted.
