# True earnings and recorded cash

Home shows six measures for the last 30 Kolkata calendar days, including today. Select a card to open its contributing transactions in Income → Overview. The drill-down accepts a different date range and links each item to its TrustLedger evidence. [Phase 11 report](phases/PHASE_11_REPORT.md)

| Measure | Calculation |
|---|---|
| Earned income | Recorded base earnings plus incentives and tips. Settlement bonuses already rolled into incentives stay included once. |
| Received cash | Posted payout and other income receipts, dated by actual receipt. Expected settlement and scheduled payout dates remain separate. |
| Recorded work costs | Recorded platform deductions plus separately posted work expenses. |
| Net work earnings | Earned income less recorded work costs. Partial cost records produce a net figure based on the costs available. |
| Personal spending | Posted household expenses. Financial obligations and other expenses remain separate from personal spending and work costs. |
| Remaining recorded cash | Received cash, plus signed refunds, reversals and financing movements, less all posted expenses. Opening balances and inferred bank balances are outside this period measure. |

Platform deductions reduce net work earnings. Actual deposits already reflect deductions withheld from the payout, so the cash calculation uses the receipt amount as posted. An earning and its receipt answer different questions. Reconciliation can attach several observations or allocate part of a receipt without creating a second financial event. Internal and savings transfers contribute zero to these measures. Record a platform fee once, using the earning deduction field if it was withheld there.

## Example

A fictional worker records ₹1,500.01 base earnings, ₹200.00 incentives and ₹99.99 tips. Platform deductions are ₹100.00. The platform deposits ₹1,700.00. The worker records ₹400.00 in fuel and ₹300.00 in household costs.

| Measure | Amount |
|---|---:|
| Earned income | ₹1,800.00 |
| Received cash | ₹1,700.00 |
| Recorded work costs | ₹500.00 |
| Net work earnings | ₹1,300.00 |
| Personal spending | ₹300.00 |
| Remaining recorded cash | ₹1,000.00 |

## Coverage and dates

The summary uses posted canonical events only. Pending, rejected, voided, hypothetical and estimated records are excluded. Use an inclusive start and end date in India time. Earnings and expenses use the local occurrence date. Payout receipts use `received_at`. Periods span at most 366 calendar days. Currencies are reported separately.

All values use exact decimal strings. `recorded_only` means the figure represents the available records with unknown overall coverage. `unknown` returns a null amount. No work cost records means work costs and net work earnings are unknown. A known positive deduction can support recorded work costs while separately posted expenses remain unknown. Absence of receipts or household costs is unknown. Remaining cash requires observed cash effects in both directions. A genuine calculated zero is available when the recorded inputs offset each other. Flags describe record coverage only, and each figure may omit unrecorded activity.

## Authenticated API

- `GET /api/v1/summary/recorded-activity` takes `start_date`, `end_date` and optional `currency` (default INR). Returns all six values, their coverage, missing inputs, amounts by earnings component, recorded deductions and work expenses, and net cash adjustments.
- `GET /api/v1/summary/recorded-activity/transactions` takes the same dates and currency, a `metric` key, and optional `offset` and `limit`. Returns transaction IDs, local dates and the signed amount contributed to the selected measure. Select a transaction to open the existing details endpoint.

Existing net earnings, forecasts, exports and safe-to-spend contracts keep their established period and accounting rules. Phase 11 adds read-only views over the canonical ledger. Deployment uses the existing migration head.
