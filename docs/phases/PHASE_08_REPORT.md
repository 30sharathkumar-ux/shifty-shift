# Phase 08 completion report

14 December 2026 · Windows x64 · Synthetic records and mocked providers

**Implemented and verified locally.** The detailed roadmap entry is in [READMEdude.md](../../READMEdude.md). [Extraction and privacy contract](../FINANCIAL_EXTRACTION.md) · [Current status](../IMPLEMENTATION_STATUS.md) · [Limitations](../KNOWN_ISSUES.md)

## Engineering findings and decisions

The source review followed the local SMS parser, the restricted Gmail body parser, selected messages, payout CSV, receipt and settlement text, isolated PDF extraction, approved image OCR, bank statements and simulated AA through their shared queue. The adapters already produce typed observations. Phase 08 adds normalization after those checks and before persistence. Nothing fetches a personal inbox or authenticates to a bank.

- The old receipt path could pick an unrelated number or substitute today's date. A single explicit date and valid labeled amount are now required. Preview scores measure coverage of documented checks. Ambiguous cases require worker review.
- Optional AI can suggest the economic purpose of an eligible ambiguous bank memo on explicit selection. The model sees a closed vocabulary and direction-compatible choices. The server validates its cue and label. The model has no authority over amounts, dates, permissions or posting. The separate OCR adapter accepts a bounded transcript only.
- New candidate snapshots distinguish source facts, derived classification, reasons, per-field provenance and worker decisions. Consent for evaluation is independent of confirmation. Original evidence remains available for replay checks under the existing retention policy.
- Correcting purpose uses the pending review lock, original amount, direction and date. It can never manufacture earnings from a bank receipt. Refunds, reversals, financing and transfers remain independent events. Insurance maps to a financial obligation expense. Available balance, expected payouts, actual receipts and earnings remain separate.
- Revision `0007_extractions` adds one worker-scoped metadata table. No financial backfill or second ledger. Apply the migration on managed databases before starting updated writers. Use the [recovery procedure](../data-contracts.md). No dependencies or native permissions were added.

## Synthetic evaluation

[54 versioned inputs and expected outputs](../../demo_data/extraction-v1.json) · [Full confusion matrices, per-class precision and recall, per-source counts, field scores and misses](../fixtures/extraction-v1-results.json)

| Measurement | Deterministic | Hybrid with mock |
|---|---:|---:|
| Classification exact, micro precision and recall on valid records | 35/41 · 85.37% | 39/41 · 95.12% |
| Macro F1 across 17 labels including unknown | 0.9101 | 0.9718 |
| INR amount, currency, day and direction, each | 41/41 | 41/41 |
| Supplied transaction reference precision and recall | 29/29 | 29/29 |
| Status | 35/41 | 35/41 |
| Annotated counterparty and platform, each | 2/2 | 2/2 |
| Settlement component checks | 6/6 on one complete example | 6/6 on one complete example |
| Invalid inputs rejected | 13/13 | 13/13 |
| Accept versus reject accuracy | 54/54 | 54/54 |
| Median / p95 local processing time | 0.1385 / 1.4541 ms | 0.1390 / 1.4792 ms |
| Model requests / approximate prompt and response tokens | 0 / 0 | 6 / 683 |

The synthetic set spans 30 bank rows, six SMS, three Gmail messages, three selected lines, two CSV imports, six receipts, two settlements and two AA records. A valid record may still be pending, failed or uncertain. Acceptance measures safe extraction into review. It does not indicate eligibility for posting. Reference absence was preserved on the other 12 valid cases. Exact non-null field matches yielded 100% precision and recall for amount, currency, day, direction and reference. Status precision and recall were both 85.37%. See the [scoring method](../FINANCIAL_EXTRACTION.md#confidence-and-evaluation).

| Empirical label agreement by evidence band | Deterministic | Hybrid with mock |
|---|---:|---:|
| Supported by rules | 15/15 | 15/15 |
| Review | 11/11 | 11/11 |
| Abstained or unresolved | 9/15 | 9/10 |
| Validated suggestion | No calls | 4/5 |
| Rejected | 13/13 | 13/13 |

Six ambiguous bank descriptions had unknown purpose and uncertain status under deterministic rules. The mock suggested the intended class for rider tyre depot, market vegetables, payroll remittance and auto sweep. It incorrectly suggested work expense for a personal garage service. NEFT stipend remained unresolved. The sixth request returned no suggestion for a partner adjustment whose expected label was unknown. No suggestion changes the underlying status. A worker must verify each decision. All other source groups matched their annotated labels including rejections.

This benchmark uses fixed mock responses and small template families. The new records are synthetic, some share the restricted grammars or fixtures used in earlier phases, and no production accuracy, calibrated probability, external latency or cost can be inferred. File decoding and mocked OCR are covered by integration tests separately.

## Verification and reproduction

From `backend` using the Python 3.12 virtual environment, run the following PowerShell commands. The evaluation also needs the mobile installation and Node 22 on PATH.

```powershell
$env:PATH=(Resolve-Path .venv/Scripts).Path+';'+$env:PATH
python -m pytest -q -W error --tb=short
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase08-migration.db"
python -m alembic upgrade head
python -m alembic heads
python -m alembic check
python -m compileall -q app scripts
python -c "from app.main import app; schema=app.openapi(); print('OpenAPI',len(schema['paths']))"
python -m scripts.evaluate_extraction
```

The full suite passed 112 tests with two PostgreSQL-only skips. SQLite reached a single head at `0007_extractions` without drift. Fresh, seeded, unversioned and recovery tests passed, including all 14 historical projection rows and four worker/period summary comparisons. Compilation passed and OpenAPI generated 71 paths. The development database was not used for these tests.

The dedicated run used disposable PostgreSQL 17.12 on loopback port 55458 with 16 MB shared buffers. Use a fresh local test directory and isolated local-only cluster. The fixture creates a unique database, upgrades to head, compares metadata and drops that test database after each case. Run in a separate backend shell with the virtual environment active and PostgreSQL tools on PATH.

```powershell
$pgData="$env:TEMP/shift-phase08-pg"
initdb -D "$pgData" -U phase08 -A trust --encoding=UTF8 --locale=C
pg_ctl -D "$pgData" -l "$env:TEMP/ss08-pg.log" -o "-h 127.0.0.1 -p 55458 -c shared_buffers=16MB" -w start
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase08@127.0.0.1:55458/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py tests/test_financial_extraction.py
pg_ctl -D "$pgData" -m fast -w stop
```

All 35 passed, including the two lock-specific cases, interrupted batches, lease recovery, duplicate delivery, isolation, correction replay, evaluation opt-in and grant revocation. PostgreSQL migration and schema comparisons passed.

From `mobile`, repeat the first three commands on Node 22.24.0 and 24.13.0. Export with Node 22.

```powershell
node -v
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18718/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase08-web"
```

Both runtimes passed all 30 tests and TypeScript. Expo exported 330 web modules. Chrome exercised the served export against an isolated local API. Use separate backend shells for the two server commands.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase08-final.db"
$env:CORS_ORIGINS='["http://127.0.0.1:18719"]'
$env:LLM_PROVIDER='deterministic_fallback'
$env:GMAIL_ENABLED='false'
python -m uvicorn app.main:app --host 127.0.0.1 --port 18718
python -m http.server 18719 --bind 127.0.0.1 --directory "$env:TEMP/shift-phase08-web"
```

In Chrome, local startup, Income → Inbox, the [statement file](../../demo_data/phase08_bank_review.csv), evidence paths, unavailable-model fallback, explicit work expense correction, pending settlement rejection, revocation and both simulated AA pages passed. SMS sample preview and discard, pasted HPCL receipt preview, Inbox submission, merchant display, rejection and Plan startup also passed.

Initial runs exposed extra defaults in the published review example and an invalid expiry test that put retention before observation. The serializer now omits unused correction fields and the test ages both timestamps. A browser check clicked during refresh and a later assertion assumed the same candidate would remain expanded. Repeating after refresh and expanding the remaining candidate verified the intended flow. The hidden local server needed stdout redirection for access logging. All final regression gates above passed.

## Changed files

Paths below are relative to the project root.

| Area | Files |
|---|---|
| Migration and persistence | `backend/alembic/versions/0007_extractions.py`, `backend/app/main.py`, `backend/app/models/extraction_v1.py`, `backend/app/models/ledger.py` |
| Contracts under `backend/app/schemas` | `financial_extraction.py`, `bank.py`, `csv_import.py`, `extraction.py`, `jobs.py`, `ledger.py` |
| Services under `backend/app/services` | `financial_extraction.py`, `bank_statements.py`, `csv_import.py`, `document_extractor.py`, `selections.py`, `inbox.py`, `ledger.py` |
| API under `backend/app/api/routes` | `extract.py`, `ledger.py` |
| Client under `mobile/src` | `api/client.ts`, `types/api.ts`, `ingestion/extractionReview.ts`, `screens/ExtractionReview.tsx`, `screens/InboxPanel.tsx`, `screens/BankInbox.tsx`, `screens/IncomeLedgerScreen.tsx` |
| Verification | `backend/tests/test_financial_extraction.py`, `backend/tests/test_ledger_migration.py`, `mobile/tests/extractionReview.test.mjs`, `mobile/package.json`, `.github/workflows/ci.yml` |
| Benchmark and examples | `backend/scripts/evaluate_extraction.py`, `demo_data/extraction-v1.json`, `demo_data/phase08_bank_review.csv`, `docs/fixtures/extraction-v1-results.json` |
| Documentation | `README.md`, `docs/FINANCIAL_EXTRACTION.md`, `docs/IMPLEMENTATION_STATUS.md`, `docs/KNOWN_ISSUES.md`, `docs/data-contracts.md`, `docs/INBOX.md`, `docs/SHARED_DOCUMENTS.md`, `docs/BANK_AND_AA.md`, this report |

No native Android build was attempted. The documented storage blocker remains open. Gmail, AA, OCR and AI verification used simulations, mocks or disabled-provider fallback. Live approval, general document understanding, cross-source reconciliation and settlement matching remain outside this milestone. Phase 09 was not started.
