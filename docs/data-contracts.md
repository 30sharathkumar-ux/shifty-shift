# ShiftShield ledger v1

Phase 02 · 14 December 2026 · [Decision](adr/0002-canonical-ledger.md) · [Fictional examples](fixtures/ledger-v1.json)

## Accounting boundary

A posted canonical transaction is the write authority. The [posting service](../backend/app/services/ledger.py) writes each confirmed earning or expense, its compatibility row and its projection link in a single transaction. Existing reads, summaries, exports and forecasts still use Earning and Expense. **Count only those projections when computing existing totals.** A canonical read is a separate representation of the same money.

Manual entry, CSV commit, copilot confirmation and synthetic demo seeding all use the posting service. In the new inbox, only explicit confirmation can post an event. Raw alerts, pending or rejected candidates and connection activity have no financial effect. The same amount on its own never proves identity.

| Economic type | Direction | Meaning for v1 |
|---|---|---|
| earning | credit | One Earning. Amount is gross + incentive + tip before platform deductions. Subtract the two components to recover the legacy gross. |
| expense | debit | One Expense. The existing expense classification controls which totals include the cost. There is no inferred source allocation. |
| payout_receipt | credit | Received money with its own received_at. No second earning. |
| loan_proceeds / loan_repayment | credit / debit | Separate financing events without a projection. |
| transfer, refund, reversal | as observed | Standalone events without a projection. No automatic corrections or settlement allocation. |
| unknown | as observed | Pending or rejected candidate only. Confirmation fails. |

The candidate retains the external reference, optional masked account and platform. The linked earning keeps its source, component amounts and reference. An event may have a planned payout with no observed receipt. Phase 09 supports reviewed evidence matching and partial allocations. No balance, cash completeness or partner verification claim is implied.

## Representation and dates

- Python Decimal and SQL NUMERIC use scale 2. Inputs and legacy components support 12 integer digits. The canonical amount uses NUMERIC(15,2) to hold the sum of three components. SQLite has numeric affinity. The application validates precision and reads Decimal values. PostgreSQL enforces the declared precision.
- V1 inbox amounts are positive INR strings such as `"850.00"`. Numbers, extra decimal places, exponents and signs are invalid. Money on the wire stays a decimal string. The typed client performs no financial arithmetic. Existing CSV parsing and summary rounding use ROUND_HALF_UP to two places. Historical currencies and amounts remain unchanged. There is no currency conversion.
- Supply an ISO 8601 timestamp with a UTC offset or Z for inbox entries. Store and return UTC instants. SQLite loses offset metadata, so existing naive database timestamps are interpreted as UTC. An offset already lost before this migration cannot be recovered. Legacy API request formats remain supported.
- occurred_at is the earning or spending instant, or the occurrence of another event. payout_at is the recorded platform payout date. received_at is populated for a receipt. observed_at records evidence intake. created_at records posting or the original legacy creation time.
- effective_date is the Asia/Kolkata calendar day of occurred_at. A day includes local midnight and excludes the next midnight. For example, 13 December 2026 at 18:30 UTC begins 14 December in Kolkata. Transaction date filters include both named dates. Existing summary endpoints retain their own timestamp filters.

## State transitions

| Resource | Permitted transitions and guards |
|---|---|
| Connection | Creation with an owned granted consent and explicit fixture_import scope yields active. Repeating the same request returns that connection. Revoking the connection or its consent stops new intake and confirmation, clears the cursor and credential reference and leaves history intact. Regranting consent does not restart a revoked connection. An expires_at deadline makes access inactive and the response expired. Synthetic fixtures have no default connection expiry. |
| Evidence | Ingestion creates one immutable structured observation. The evidence endpoint exposes only its allowlisted fields up to retain_until, 30 days after observation. Confirmation after that deadline fails. Access ends at the deadline. Phase 10 clears optional source details on request or in a scheduled cleanup. |
| Candidate | Pending version 1 becomes confirmed version 2 with one transaction ID, or rejected version 2 without one. A conditional update locks the expected pending version. Identical retries return the terminal result. Stale or opposing decisions return 409. Invalid or expired observations may be rejected. Correct an unposted fixture by rejecting and resubmitting with a fresh external ID. |
| Canonical transaction | A historical row enters posted with review_state legacy. A new posting enters posted with review_state confirmed. The legacy DELETE path atomically marks the event voided, records voided_at and an audit event and removes its projection and compatibility row. The original amount and identity remain for history. A replay cannot resurrect a void. |
| Projection | Exactly one earnings or expenses target per posted earning or expense. Other event types have none. Rejected items, receipts and voided entries contribute zero rows to existing reports. |

Mode, provenance, verification and review state are independent. Synthetic workers yield synthetic events. Other workers default to sandbox because v1 has no live financial connector. Backfill carries legacy provenance and earning verification forward. Expense voice entry maps to manual verification. New fixture imports are imported, with no verification upgrade on confirmation. A missing confidence is unknown.

## Phase 13 work sessions

Revision 0011_work_sessions adds worker-confirmed sessions and unique worker/transaction attribution. Profitability reads recorded canonical earnings, assigned work costs and settlement timing. Comparisons expose their matching window, sample and availability. Session changes leave accounting totals intact. See [work sessions and profitability](PROFITABILITY.md).

## Phase 12 platform settlements

Revision 0010_settlements adds one expected settlement per tracked earning and worker-scoped debit-reversal links. Receipts reuse the existing canonical transactions and allocation history. Expected and revised terms, discrepancies and local complaint drafts do not post cash or earnings. [Settlement API and state rules](SETTLEMENTS.md)

## Phase 11 recorded activity

The read-only summary and contribution paths use posted canonical events, separate currency, exact Decimal values and inclusive Kolkata calendar dates. Received cash follows the receipt timestamp. Each amount has an explicit coverage flag. [Measure definitions and API](RECORDED_ACTIVITY.md)

## Phase 10 TrustLedger extension

Revision 0009_trust_evidence adds a canonical import channel and a retained evidence deletion marker. Ledger details expose redacted source traces, separate trust and confirmation fields, corrections and audit history. Public entry requests cannot claim partner verification. An owner can erase optional evidence while retaining accounting facts and replay controls. See [TrustLedger API and retention](TRUST_LEDGER.md).

## Phase 09 reconciliation extension

Revision `0008_reconciliation` permits many confirmed candidates per transaction. An observation has one current transaction. The immutable source, typed ownership constraints and single active compatibility projection per financial posting remain. A worker-scoped `reconciliation_changes` sequence records the action, previous and target IDs, reason codes, time and optional amount. Its revision protects manual decisions across clients. A merge retires the duplicate. Splitting creates an independent posting. A posted purpose correction makes a replacement and preserves the original voided event. Allocation changes record absolute amounts with two decimal places and never post money. See [matching, API fields and recovery](RECONCILIATION.md).

## Phase 08 extraction extension

Revision `0007_extractions` adds `candidate_extractions` with a composite worker and candidate foreign key, one frozen extraction JSON snapshot, and optional terminal correction, timestamp and evaluation permission. It makes no historical financial writes. Downgrade is guarded when snapshots exist. The unversioned local SQLite demo creates the table through existing startup metadata.

New queued candidates include an optional `extraction` during evidence retention. Corrections use the same versioned review endpoint and change only the pending classification on explicit confirmation. Financial evidence, balances, components, transaction identity and dates cannot be overwritten by a suggestion. See the [versioned contract and projection mapping](FINANCIAL_EXTRACTION.md). The API retains normalized INR decimal strings. Excess CSV precision is now invalid before rounding.

## REST surface

Phase 07 adds duplicate-safe statement and simulated AA evidence within each origin. Confirmed gig credits use `payout_receipt`, with a received time and no earning projection. Candidates expose bank evidence metadata only during its retention window. Overlap detection and future matching keys are described in the [bank evidence contract](BANK_AND_AA.md).

All paths below are relative to `/api/v1` and require a worker bearer session. The server derives the worker. New request objects accept schema_version 1 (default 1), reject extra fields and use UUID resource IDs. See [Pydantic contracts](../backend/app/schemas/ledger.py), [handlers](../backend/app/api/routes/ledger.py), [TypeScript](../mobile/src/types/api.ts) and [client](../mobile/src/api/client.ts). The running API exposes OpenAPI at `/openapi.json`.

| Method and path | Input and result |
|---|---|
| GET /connections | Page of connections. Credentials and cursors are private. |
| POST /connections | ConnectionCreate → ConnectionOut. Use the consent from GET /consent for a fictional source created with POST /sources. |
| POST /connections/{id}/revoke | Returns the resulting connection. Repeating the request is safe. |
| POST /inbox/imports | EvidenceImport plus a required Idempotency-Key header → CandidateOut. Earning sources must be owned, active and match the consent's source name. |
| GET /reconciliation/conflicts | Paginated proposals, groups, allocations and decision history, or a candidate-specific comparison. |
| POST /reconciliation/resolve | Required Idempotency-Key and observed revision. Returns the recorded change. |
| GET /inbox/candidates | Page of candidates. Optional review_state. |
| POST /inbox/candidates/{id}/review | CandidateReview with decision confirm or reject and the version read by the client → CandidateOut. |
| GET /transactions | Page of TransactionOut. Optional start_date, end_date, category, provenance and status. Default posted. A bounded pair spans at most 366 calendar days. |
| GET /transactions/{id}/evidence | Array of EvidenceOut. Empty for events without available inbox evidence. |

Pages use limit 1–100 (default 50, or 25 for reconciliation) and offset 0–100000. Reconciliation groups use creation time with an ID tie-breaker, pending comparisons use candidate ID and decisions use descending revision. Connection creation, fixture import and review require the development demo gate and a synthetic worker. The structured import endpoint accepts fictional financial fields only. Evidence responses omit external IDs, hashes, account and reference data. See the [Phase 03 inbox contract](INBOX.md) for sync, jobs, explicit selections and optional CSV review.

Auth, validation and conflict responses use the existing detail and request_id envelope. Expect 401 for invalid credentials, 403 for a disabled fixture operation, 404 for unavailable owned resources, 409 for a state or identity conflict, 422 for invalid input and 429 for throttling.

## Identity and replay rules

The [relational definition](../backend/app/models/ledger_v1.py) adds six tables. All are worker-owned. Composite foreign keys enforce same-worker references across connections, consent, sources, evidence, candidates, transactions and projection targets. Four new unique indexes on existing tables provide the exact owner keys required by SQLite.

| Relation | Key and collision policy |
|---|---|
| data_connections | Unique worker_id, provider, consent_id. A terminal connection is never reactivated by a retry. |
| financial_evidence | Unique worker_id, connection_id, external_id. Equal normalized SHA-256 content reuses the candidate. Changed content conflicts even with a new request key. |
| transaction_candidates | Unique worker_id with evidence_id. Multiple candidates can share a transaction_id as of 0008. The transaction FK includes economic_type. SQL checks tie version, decision and transaction presence together. |
| canonical_transactions | Unique worker_id, operation_key. For projections the stable UUID is UUIDv5 using the worker namespace and `earning:<row UUID>` or `expense:<row UUID>`. Other confirmed events use a candidate-scoped operation key. |
| ledger_projections | Primary key transaction_id. Each non-null earning_id and expense_id is unique. A check enforces exactly one compatible target. The earning source matches both the event and the legacy row. |
| reconciliation_changes | Primary key worker_id, revision. Worker-scoped candidate and transaction references. Positive revisions, known actions and valid allocation pair shape enforced in SQL. |
| ledger_operations | Primary key worker_id, SHA-256 of Idempotency-Key. The normalized request hash includes the request model. Changed payload or reuse across endpoint models conflicts. The receipt commits with the write. |

Use a fresh opaque key of 1–128 ASCII letters, digits, dots, underscores, hyphens or colons for each intent. Keep it stable across retries. The header is optional for legacy POST /earnings, /expenses, /earnings/import/commit and /copilot/confirm-entries. Without it, original behavior applies, including the worker/source/reference uniqueness rule and CSV fingerprints. Identical manual entries without a key can represent distinct work. Manual retries return the original row or 409 after voiding. CSV retries return the original result. Copilot retries return saved IDs and recompute the current summary. Import retries return the current candidate state. Operation receipts store hashes and result identifiers or counts, excluding raw uploads and summary snapshots.

## Upgrade and forward recovery

1. Stop writers. Record the current revision, take a consistent database backup and check that the backup can be read. Save row counts and per-worker, per-period summaries in a protected location. Use a separate database for rehearsals.
2. From backend with the environment activated, point DATABASE_URL at the Alembic-managed database. Run `alembic current`, `alembic upgrade head`, `alembic heads` and `alembic check`. Expected head is `0011_work_sessions`. Use an online connection because the ledger migration reflects and reads existing records.
3. [Revision 0004](../backend/alembic/versions/0004_canonical_ledger.py) creates indexes and tables and [backfills](../backend/app/models/ledger_backfill_v1.py) in batches of 500. Each old ID is preserved. Missing owners or foreign sources abort the upgrade. SQLite explicitly begins a transaction before DDL. Historical rows are never edited or merged.
4. Before admitting writes, compare earnings and expenses counts with the respective projection counts, check for orphan links, verify old rows and compare summaries. On SQLite run `PRAGMA foreign_key_check`. The local pre-Alembic demo path uses the same backfill under BEGIN IMMEDIATE on first launch and remains unversioned. Never apply the initial Alembic migration over that populated store. A managed store must be upgraded with Alembic.
5. If migration fails, keep writers stopped. Inspect the revision and tables, correct ownership only from evidence, then retry on a clean copy. Restore the verified snapshot if needed before any new writes. Revision 0004 deliberately refuses downgrade because legacy rows cannot reconstruct reviews, receipts or voids. After new writes, preserve a second backup and roll forward with a corrective migration, reconcile by worker and stable ID, and repeat the comparison before reopening. Avoid an older writer against the migrated schema.

Run `python -m scripts.ledger_fixtures` from backend to regenerate the examples. Run `python -m pytest -q -W error` for the [migration](../backend/tests/test_ledger_migration.py) and [contract](../backend/tests/test_ledger_contracts.py) checks with the rest of the suite. Run `npm run typecheck` from mobile. Keep the v1 migration helpers frozen for future revisions.
