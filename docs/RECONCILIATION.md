# Cross-source reconciliation

Phase 09 · 14 December 2026 · [Verification report](phases/PHASE_09_REPORT.md) · [Accounting contract](data-contracts.md)

## Reviewing a payment

1. In **Income → Inbox**, inspect the pending amount, direction, date, classification and source. Correct an uncertain classification before comparing.
2. Select **Confirm**. When a posted event is plausible, compare the amount, date, source, counterparty, reference suffix and reasons. **Link to this transaction** attaches the observation without adding money. **Keep separate and post** records an independent event. Reject incorrect material in the inbox. A collision cannot be linked.
3. Open **Review matches → Review evidence** for a posted transaction. **Split into separate posting** counts one attached observation independently. **Merge duplicate** moves a singleton to a compatible transaction and voids the duplicate. **Move evidence** reassigns a shared observation without voiding either group. Split or merge again to reverse the economic effect. The original IDs and reason codes remain in **Decision history**.
4. For a standalone non-earning observation, select a supported classification and review its effect. This voids the old posting and makes a replacement, preserving the extraction. **Restore original** reinstates the original classification with a new transaction ID. The process never edits dates, amounts or source records. Check the combined total after a split. If multiple observations are for a single misclassified event, avoid confirming a new independent event unless it is intended.
5. For an earned amount paid in parts, choose **Select earning** and **Select receipt**. Enter the total amount for that pair, review and confirm. Use **Release allocation** before editing or voiding an allocated event. Allocations can span pages and can be replaced. They have no effect on earnings, expenses or received money.

Example with synthetic data. An earning of ₹800.01 before ₹50.00 of deductions accommodates ₹750.01. Assign ₹600.00 from one posted receipt and ₹150.01 from a second ₹350.01 receipt. The remaining ₹200.00 can cover another earning. A second notification of either receipt contributes zero additional capacity. **Expected payouts, earned income and received money stay separate.** Refunds, reversals, internal transfers and financing events retain their observed direction as independent events. They cannot create earnings, expenses or receipt allocations. Nothing here automatically cancels a different historical event.

## Matching rules

The server checks the authenticated worker's **posted** events during explicit confirmation. Pending observations have no economic effect. Each confirmation runs the check again under a write lock, even when the preview returned no proposals. No model, provider request or linkage library is involved.

- Block on worker, currency, direction and economic type. Retrieve equal amounts within 48 hours, plus equal references irrespective of amount or time to detect contradictions. Also check the same source's active earning projections, including immediate CSV imports. Exclude the current transaction.
- Compare references case-insensitively, preserving leading zeros and punctuation. Ignore generated operation keys. Different supplied references, different earning sources, known different account keys or different account masks stay separate. With no common reference, require equal amounts plus the same Kolkata day or a matching normalized counterparty within 48 hours.
- An amount conflict, time gap over 48 hours, conflicting earning components, different purpose or conflicting known counterparties makes a proposal non-linkable. Check the entire target group so one weak notification cannot bridge contradictory accounts or references. Expired evidence cannot authorize a link.
- Only a single compatible non-earning target with the same meaningful reference, same instant and a shared account key or same connection and mask qualifies for exact linking on confirmation. A reference must have at least six characters, contain variation and pass the placeholder check. A masked suffix alone across connections is insufficient. All other proposals need a decision. The client displays comparisons even for exact matches. A plain API confirmation with an unresolved ambiguity returns HTTP 409.

| Ranking signal | Points |
|---|---:|
| Same supplied reference | 6 |
| Same scoped account | 3 |
| Equal amount | 2 |
| Same local day | 2 |
| Same normalized counterparty | 2 |
| Different parser versions | 1 |
| Same earning instant and components with a missing reference | 3 |

Points rank suggestions. No point threshold authorizes a merge. See [pair scoring](../backend/app/services/matching.py) and [synthetic benchmark](fixtures/reconciliation-v1-results.json). An unrelated same-day, same-value payment can look exactly like a redacted alert. Confirm against the source.

## CSV identity

The original SHA-256 prefix uses source, UTC earning instant, two-decimal gross, incentive, tip, deductions and currency. Recompute it for prior earnings, including those with supplied references. Identical references and fingerprints remain duplicates. Changed components behind a reused reference fail validation. Different supplied references can represent separate work. When the fingerprint agrees but only one side has a supplied reference, preview flags the row for review. Use queued CSV import in Inbox to resolve it. The immediate path cannot post a review row. A worker-approved separate earning keeps a colliding reference on evidence if the legacy source uniqueness constraint prevents reuse.

## API and write guarantees

All paths are under `/api/v1` with the existing authenticated worker session.

- `GET /reconciliation/conflicts?offset=0&limit=25` returns the worker revision, pending comparisons, posted groups, current allocations, decision history and a paging indicator. Pagination applies independently to underlying pending rows, posted transactions and changes. Use `candidate_id` and optional valid `correction` for a lightweight pending preview. The complete ledger remains available via the existing transactions endpoint.
- `POST /reconciliation/resolve` requires `Idempotency-Key`, a current integer `revision` and one decision from the table. Reuse the same key and identical payload if a response is lost. Replays return the saved result before checking freshness. A stale revision, incompatible target, changed payload for the same key or unsafe financial transition returns 409. Refresh before deciding again.
- `GET /transactions/{id}/evidence` lists retained observations for a posting. Retention, provider and grant checks continue to apply. The original candidate, immutable evidence and extraction remain distinct from the posting. A subsequent classification change disqualifies the earlier label from Phase 08 evaluation.

| Action | Additional fields |
|---|---|
| `link` or `separate` | Pending `candidate_id`, target `transaction_id` only for link, optional pending correction and evaluation consent |
| `merge` or `relink` | Confirmed `candidate_id`, target `transaction_id` |
| `split` | Shared `candidate_id` |
| `correct` | Standalone `candidate_id`, allowed `classification` or `original` |
| `allocate` | Posted `earning_id` and `receipt_id` **transaction IDs**, absolute INR string `amount` such as `"150.01"`. Use `"0.00"` to release. |

The worker row is locked before matching and writing. PostgreSQL serializes that worker's writes. SQLite serializes writers. Conditional candidate updates, operation receipts, changes, audit entries and compatibility projections commit together. Each change has a unique worker revision. Latest absolute allocation per pair wins. Both sides are capped using Decimal, including deductions on earnings. Releasing an existing allocation needs no new source access. A voided event never contributes to a projection.

## Deployment and limits

Back up the database and stop older writers. Run `python -m alembic upgrade head` and `python -m alembic check` before restarting managed stores. Revision `0008_reconciliation` relaxes only the transaction membership uniqueness rule. SQLite rebuilds the candidate table with its dependent extraction snapshots inside a transaction. PostgreSQL drops the specific constraint in place. Unversioned SQLite demos upgrade at startup. A downgrade with decision history fails closed. Roll forward or restore a consistent backup.

No historical automatic consolidation, balance reconstruction, provider verification, unrestricted manual force-link, fuzzy party resolution or automated settlement scheduling is included. A missing-reference event beyond the 48-hour window may be missed. Review the source before posting. See [known issues](KNOWN_ISSUES.md).
