# ADR 0002 · Count each confirmed economic event once

**Accepted in Phase 02 · 14 December 2026**  
Proposed during Phase 00 on 13 December 2026.

## Context

The [current models](../../backend/app/models/tables.py) store earnings and expenses separately. The [summary route](../../backend/app/api/routes/summary.py) reads them and the [financial engine](../../backend/app/services/financial_engine.py) calculates totals. CSV imports use a supplied reference or a fingerprint scoped to worker and source. This identifies repeat rows within a source. A platform statement and a bank receipt can describe different stages of one payout.

## Decision

Worker-owned canonical transactions are the write authority. A confirmed earning or expense has one compatibility projection. The existing financial engine reads only those projections. Reading both representations as income would count that work twice.

- Record earning, planned payout and receipt instants separately. A payout receipt never creates another earning. Transfers, refunds, reversals and financing events have no v1 summary projection.
- Bind ownership to the authenticated worker. Use composite foreign keys, unique operation identities and a shared posting service for manual, CSV, copilot, fixture and demo writes. Commit event, projection, operation receipt when supplied, and audit together.
- Separate review, provenance, verification and mode. Require an explicit decision on an inbox candidate. V1 links one evidence record to one candidate. Conflicting external IDs or versions return 409. A legacy deletion removes its projection and preserves a voided event and audit trail.
- Keep Decimal arithmetic, UTC instants and Asia/Kolkata reporting dates. Retain original IDs and source references. Each legacy row maps deterministically by worker, table and ID. Equal amounts remain distinct.

## Migration and acceptance

The [v1 contract](../data-contracts.md) specifies state transitions, replay behavior and forward recovery. Fresh and seeded SQLite and PostgreSQL upgrades preserved historical records and summaries. [Contract tests](../../backend/tests/test_ledger_contracts.py) cover concurrent review, two workers, duplicate references, retries and a ₹850 earning followed by a ₹850 receipt.

Keep writers stopped on any discrepancy. Before accepting new writes, a verified pre-upgrade backup permits restoration. After new writes, retain the full canonical history and repair forward. Direct writes through an older application bypass projection consistency.

Multi-evidence reconciliation, partial or combined settlement allocations and reversible corrections need additional versioned relationships in later phases. No match is inferred from equal amounts or times.
