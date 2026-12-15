# TrustLedger evidence and provenance

In **Income → Overview → Review ledger evidence**, choose **Evidence details** on a posted or voided transaction. The detail shows the accounting amount, which observations support it, previous links, and the recorded decisions. An earning or expense projection appears only once in existing totals. Receipts, transfers, refunds and reversals retain their separate roles. [Phase 10 verification](phases/PHASE_10_REPORT.md)

## Reading the fields

| Field | Meaning |
|---|---|
| Recorded provenance and stored verification label | Original attributes kept for compatibility. An older fixture may carry a partner label from seeding. The source trust field describes the evidence available to this application. |
| Source trust | Server-derived evidence channel. Selected alerts and Gmail messages are unverified alerts, statement/PDF/receipt uploads are uploaded documents, CSV imports are imported files, and AA fixtures and demo seeds are simulated. Direct entries are worker-reported. Legacy records without an observation use the retained ledger fields and show their historical basis. |
| Extraction confidence | The parser's recorded band and optional parser score, when present. The band describes which extraction checks fired. The score retains the originating parser's scale. Neither changes source trust. |
| Confirmation and posting status | Worker review, historical posting, or voided posting. A pending observation stays in Inbox. A worker confirmation does not authenticate a bank or partner. |
| Mode | Effective `synthetic` for demo workers and synthetic transactions. Other current records display as `sandbox`. `original_mode` retains the stored value for audit. Live verification requires a future authorized source and a verified evidence contract. |
| Freshness and consent | Evidence has observation and retention timestamps and a current connection status. Retained, expired and deleted describe the evidence content. Revocation stops new collection and changes that need the connection. Previously retained details remain visible to the owner until expiry or deletion. |

Source traces contain exact decimal strings for amounts and available earnings components. Expected payouts are labeled separately. Fields are limited to dates, financial amounts, parser and source status. Raw inputs, references, identifiers from the bank, narration, account masks, credentials, and private request metadata are excluded. Direct CSV commits record the channel and expose the accepted monetary fields on the canonical event. For historical postings that lack an observation, the view cannot reconstruct the original file or identify its channel.

## Corrections and removal

Confirm or correct pending candidates in Inbox. For an eligible standalone posted observation, **Correct classification** in ledger details uses the same worker-scoped Phase 09 resolution protocol. Confirm the proposed change to void the prior event, post its replacement, and refresh totals. Use **Voided** to see former postings and their historical links. Shared observations need review in Inbox before a standalone classification correction can be made. Allocated payments need their allocations released first. Corrections preserve amount, direction, date and import trust.

**Remove source details** immediately erases optional parsed evidence from the active database. An unposted candidate becomes rejected. Posted transactions and projections stay available, with an audited deletion marker. Evidence expiration hides details at the 30-day cutoff even before the next cleanup run. Each hourly run clears a batch of up to 100 expired observations. The accounting amount, original provenance, ownership, replay keys and hashes, source type, lifecycle timestamps and decision history are retained. This operation does not erase a worker account, a compatibility ledger row, provider-side originals, existing backups or database log history. Apply backup retention separately.

## API and deployment

All paths use the existing authenticated session under `/api/v1`. Worker ownership is checked on the transaction, observation and history query. Missing and foreign IDs both return 404.

| Method and path | Contract |
|---|---|
| `GET /transactions/{id}/details` | Typed `LedgerDetail` with the canonical transaction, original mode, safe amounts, trust, confidence, timestamps, audit and optional correction choices. |
| `GET /transactions/{id}/evidence` | Existing evidence list with an explicit allowlist. Expired or removed entries are excluded. |
| `DELETE /inbox/evidence/{id}` | Owner-initiated removal of source details. Returns 204 and records one audit event. The route can be retried and works after revocation. |
| `POST /reconciliation/resolve` | Existing revision and idempotency contract. The details endpoint provides the candidate and revision for an eligible correction. |

Stop old writers and back up the database before running `python -m alembic upgrade head` and `python -m alembic check`. Revision `0009_trust_evidence` adds an optional recorded channel, a deletion marker, and a cleanup index. Existing financial rows are preserved. Unversioned local SQLite demos apply the additive changes at startup. Downgrade stops if source details have been removed. The SQL migration requires a database connection. [Recovery and financial contracts](data-contracts.md)
