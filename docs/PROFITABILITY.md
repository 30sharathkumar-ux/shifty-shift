# Work sessions and historical platform profitability

In **Income → Overview → Work sessions**, select a platform and work date. Enter the start and end in India time when known. Enter distance only when available. A session that ends after midnight belongs to its start date. A session with no known times can still be confirmed and linked to ledger records.

Choose **Find ledger entries** to assign posted earnings for the same platform and work date and any documented work expenses for that date. Confirm whether you reviewed the costs for the session. That includes a session where you reviewed the expenses and found none. **Confirm work session** saves the record. Edit or remove a session to correct its attribution. Removing a session releases its assignments for reuse. Existing earnings and expenses remain in the ledger.

## Accounting and availability

- Earned income includes recorded base earnings, incentives and tips. Subtract deductions and documented work expenses assigned to the session once. Matched receipts and settlement allocations are used for payment timing only.
- Each canonical earning or work expense can belong to one session. This phase uses explicit full-record assignment. Leave a shared expense unassigned if one session cannot reasonably bear the whole cost. The report shows the unallocated operating costs and their count for the entire selected period. Earnings without an assignment are shown separately by source.
- Net per hour or kilometre is the pooled net after assigned costs divided by all hours or kilometres in that displayed sample. Every sampled session needs posted earnings, reviewed costs and the relevant denominator. A linked ledger entry that has since been voided makes its session ineligible until reviewed. Hours must be positive and total distance must be positive. An explicitly recorded zero distance on a session is allowed. When the full sample has zero distance or an unknown required denominator, the rate is unavailable.
- Totals and rates use Decimal. Hours come from elapsed time between the confirmed instants. User-entered distance is recorded to three decimal places. The UI rounds INR rates to paise via the API.
- Paid timing uses the date when recorded allocated receipts first cover the expected amount. Due dates come from tracked settlement terms, or the posted earning's payout date where available. Delay is signed Kolkata calendar days relative to that date. The median uses only fully linked payments with a known due date. Settlements with linked reversals are left out of the timing sample.

## Which comparisons are shown

Open **Compare historical platforms** and select the two sources and one start and end date. The period uses inclusive Kolkata work dates, up to 366 days. Without a pair, the report shows the worker's platform histories in source-name order.

The paired section uses only wholly timed sessions within the same local calendar date and six-hour time band on both platforms. Both sides must have reviewed costs, posted earnings, the same declared incentive condition and the same presence or absence of recorded incentives. Unknown incentive conditions cannot enter the paired sample. Overnight sessions can contribute to an individual platform's history. Matching dates must be at least two before paired rates are shown. The report displays the exact matched dates and bands, sample sizes, denominator coverage, and observed minimum and maximum session hourly rates when available.

These are observations from the signed-in worker's records. The sample cannot establish future earnings, causal effects or a universal ranking. Differences in area, route, wait time, unassigned costs and unrecorded incentive terms can still affect the result.

## Authenticated API

| Path under `/api/v1` | Purpose |
|---|---|
| `GET /work-sessions` and `GET /work-sessions/{id}` | Active-session list and owned-session details |
| `GET /work-sessions/options` | Eligible ledger entries by source and work date. The optional current session ID includes its existing assignments. |
| `POST /work-sessions` | Confirm a completed session. Hours and distance are optional. The selected ledger entries are authoritative for the recorded amounts. |
| `POST /work-sessions/{id}/correct` | Replace the current confirmed session data using its version. |
| `POST /work-sessions/{id}/void` | Confirm removal and release attributions using the current version. |
| `GET /profitability` | Dated totals, denominator and cost coverage, optional two-source matching and observed payout timing |

Writes require explicit confirmation and an idempotency key. They use the same worker lock as canonical reconciliation. The database uniquely constrains assignment per worker and canonical transaction. Overlapping known work times are rejected across the worker's platforms. An upgrade to revision `0011_work_sessions` adds two work-session tables. Historical ledger data and settlement states are preserved. [Verification and changed files](phases/PHASE_13_REPORT.md)
