# Phase 07 completion report

14 December 2026 · Synthetic fixtures · Windows x64

## Delivered

- Added bank statement preview and queued import to **Income → Inbox** for CSV and text PDFs. The supported layouts map Indian-style date, narration, reference, debit, credit and balance headings to one INR contract. Validation checks both balances and paise. Unknown and pending economic items stay unpostable.
- Added persisted, scoped, revocable access for statements and mock deposit consent. The simulated Account Aggregator exposes pending, active, partial, complete, expired and revoked states. Its provider protocol takes a bounded grant and validates ownership and date ranges on retrieval.
- Extended the existing inbox evidence payload with redacted bank metadata. Review still uses the original candidate version and posting transaction. Gig payouts are received-payment events. Recorded delivery earnings and expected settlement dates retain their Phase 06 meaning.
- Reused the existing connection, consent, evidence, candidate, queue and ledger tables. The phase requires no migration or new dependency. The generated ledger examples for pre-Phase-07 clients still match. [Integration and compatibility contract](../BANK_AND_AA.md)

## Verification commands

| Gate | Observed result |
|---|---|
| Full backend suite, warnings treated as errors | 103 passed. The two PostgreSQL-only cases skipped on SQLite. |
| Disposable PostgreSQL 17.12 | 26 passed, including both lock-specific cases. Upgrade and schema comparison passed for each test database. |
| Bank and ledger contract rerun | 16 passed, including the final consent condition and expected-payout abstention. |
| SQLite upgrade and schema comparison | `0006_gmail_oauth` reached. Alembic found no drift. The full suite exercised preservation of historical projections and summary totals. |
| OpenAPI | Existing candidate properties remain visible, with additive bank metadata and statement endpoints. Existing ledger examples passed their compatibility test. |
| Node.js 22.24.0 and 24.13.0 | 28 tests passed on each. TypeScript passed on both. Expo web export passed under Node 22 with 326 modules. |
| Chrome | Statement picker upload, balance preview, queue, candidate confirmation, revocation, simulated consent approval and two-page retrieval passed. |

An early regression run caught an ORM comparison between naive SQLite timestamps and an aware consent deadline, a queue wrapper incompatibility, and an extra null property in older candidate payloads. The fixes kept the existing queue invocation for synthetic fixtures, used the database expiry condition for approval, and omitted absent bank metadata on older response shapes.

Run from `backend` with the project's Python 3.12 virtual environment selected.

```powershell
python -m pytest -q -W error --tb=short
python -m pytest -q -W error --tb=short tests/test_bank_statements.py tests/test_ledger_contracts.py
```

Use a fresh disposable SQLite database for the migration check.

```powershell
$env:DATABASE_URL="sqlite:///$env:TEMP/shift-phase07-migration.db"
python -m alembic upgrade head
python -m alembic check
```

For PostgreSQL use an isolated 17.12 instance whose user can create test databases. The fixture migrates each test database and checks metadata before running the test. This run used loopback port 55457 and 16 MB of shared buffers.

```powershell
$env:SHIFT_TEST_POSTGRES='postgresql+psycopg://phase07@127.0.0.1:55457/postgres'
python -m pytest -q -W error --tb=short tests/test_ingestion.py tests/test_shared_documents.py tests/test_bank_statements.py
```

Run from `mobile` using the supported Node 22 and 24 runtimes.

```powershell
npm test
npm run typecheck
$env:CI='1'
$env:EXPO_NO_TELEMETRY='1'
$env:EXPO_PUBLIC_API_BASE_URL='http://127.0.0.1:18707/api/v1'
node node_modules/expo/bin/cli export --platform web --max-workers 1 --output-dir "$env:TEMP/shift-phase07-web"
```

For Chrome, serve the web export on loopback port 18708. Point an API on 18707 at a disposable SQLite database with the web origin allowed. Use the demo profile, select the sample via the file picker, review balances, queue and confirm a candidate, and revoke. In the simulated AA panel, request and approve consent, retrieve both pages, and revoke.

## Scope limits

The fixtures use an explicit synthetic account alias and stable references. General layout extraction, cross-origin matching, account identity reconciliation and settlement allocation remain separate roadmap phases. Production AA access requires the eligible regulated participants and approvals described in the integration guide. Android builds and device verification remain deferred under the documented storage blocker. [Known issues](../KNOWN_ISSUES.md)
