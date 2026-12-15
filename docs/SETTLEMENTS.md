# Platform settlements and payment differences

In **Income → Overview → Review settlements**, choose a posted INR earning, review the expected amount and enter its due date. A reviewed delivery statement can supply those values. For a direct earning without a statement, the amount offered is base earnings plus recorded incentives and tips less platform deductions. Check that estimate and the platform schedule before saving.

A settlement tracks one existing earning, which may contain an entire platform statement. Linking received money uses the same many-to-many allocations as **Inbox → Review matches**. One settlement can have several receipts, and one receipt can pay portions of several earnings. Enter the amount assigned to this settlement from each receipt. A linked debit reversal reduces net received. Release reversal links before reducing receipts below the linked reversals. Neither the expectation nor reviewing links posts additional money.

**Example.** A fictional settlement expects ₹3,200.00. A linked ₹2,800.00 deposit leaves ₹400.00 outstanding. If it arrives before the due date the settlement is partially received. After the Kolkata due day ends it is overdue with a partial payment. Link a later ₹300.00 receipt and record an approved terms correction to ₹3,100.00. The difference becomes ₹0.00 and the state becomes adjusted.

## Status and evidence

| State | Meaning |
|---|---|
| Pending | No net receipt and the due day has not passed. |
| Partially received | Some money arrived before or on the due date and an amount remains outstanding. |
| Matched | Net receipts equal the recorded expectation. |
| Adjusted | Revised terms or a linked reversal explain a completed amount. The original terms remain in history. A confirmed cancellation sets the expectation to zero. |
| Overdue | The Kolkata calendar day after the due date has begun and a difference remains outstanding. |
| Disputed | An open local complaint draft is linked and a payment difference remains. |
| Reversed | The earning was voided or the recorded receipts were fully offset by linked debit reversals. |
| Overpaid | Net received exceeds the recorded expectation. |

The review date, original and current due dates, receipt dates, reversal amounts and difference show the timing and source of a discrepancy. An overdue status describes the schedule and recorded evidence. It does not establish wrongdoing. The difference equals expected minus net received. The API represents an excess as a negative difference.

**Correct settlement terms** preserves the original expectation and date. For a revised delivery statement, choose its pending Inbox candidate for the same source. Saving the correction uses it as evidence and removes it from pending review so it cannot post a second earning. Compare incentives before bonuses and deductions where the original and revised statements both recorded those fields and the details remain available. A bank credit only supplies a cash amount. An adjustment with manual terms does not infer individual components.

## Complaint draft

Use **Preview complaint draft**, review the factual amounts, dates and cited ledger entries, then choose **Confirm and save local draft**. ShiftShield stores the approved copy, evidence IDs, next authorized contact and its settlement link in **Profile → Grievances**. The next contact is Payouts or Payments Help in the platform's official worker app. The worker decides whether to contact the platform. Refresh the preview when payment or terms change. Resolving the local draft clears its disputed indicator. A later correction may close the financial difference while the saved draft remains in history.

## API and recovery

All routes are authorized against the current worker. Monetary inputs are decimal INR strings, including paise.

| Path under `/api/v1` | Purpose |
|---|---|
| `GET /settlements/options` | Page of eligible posted earnings, with recorded suggested terms |
| `GET /settlements` | Page of tracked settlements and current statuses |
| `POST /settlements` | Explicitly track an earning with an expected amount and due date |
| `GET /settlements/{id}` | Current terms, receipts, reversals, component comparison and history |
| `GET /settlements/{id}/statement-options` | Page of usable pending revision statements from the settlement's source |
| `POST /settlements/{id}/update` | Versioned change to terms or an absolute receipt or reversal allocation. Zero releases a payment link. |
| `GET /settlements/{id}/dispute` | Preview the redacted complaint draft and snapshot key |
| `POST /settlements/{id}/dispute` | Confirm the current snapshot and persist the local grievance link |

Writes require an `Idempotency-Key`. Keep the key and intent identical on retry. Mutations share the existing per-worker lock. Receipt and reversal totals cannot exceed the underlying posted amounts. Reducing a previously accepted amount is allowed after a downward correction even if the old allocation still exceeds revised terms. Forecasts, estimates, and synthetic observations without a posted payment have no receipt capacity.

Revision `0010_settlements` adds the settlement and reversal-link tables and introduces no financial backfill. Use the normal Alembic procedure for managed stores. Unversioned local SQLite applies the added tables at startup. Downgrade stops once settlement records exist. [Phase 12 verification](phases/PHASE_12_REPORT.md)
