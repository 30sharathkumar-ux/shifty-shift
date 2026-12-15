# GigFinder

Open **Plan → This Week → GigFinder** to switch between recorded historical estimates and simulated offers. History uses the signed-in worker's confirmed work sessions and assigned costs over the last 30 Kolkata calendar days. Sessions without sufficient records can have unavailable rates. Historical rates carry the record window and sample size. [Work-session coverage rules](PROFITABILITY.md)

The simulator is available to local synthetic demo profiles. All examples are fictional and carry the simulator source and listing and expiry timestamps. Requests for the simulator from an authenticated account without access show that account's history. ShiftShield currently has no registered authorized offer adapter.

## Comparing fictional offers

| Fictional route | Stated gross | Work cost | Switching cost | Work, waiting and switching | Projected net | Net per hour |
|---|---:|---:|---:|---:|---:|---:|
| A | ₹900.00 | ₹180.00 | ₹30.00 | 90 + 45 + 15 min | ₹690.00 | ₹276.00 |
| B | ₹750.00 | ₹90.00 | ₹0.00 | 75 + 10 + 5 min | ₹660.00 | ₹440.00 |

Route A's conditional ₹100.00 incentive is excluded. Projected net equals the stated base and any known guaranteed addition less work and switching costs. The hourly value divides that net by the full work, wait and switching duration. The calculation uses Decimal and rounds the result to paise. Missing costs leave the net unavailable. Missing time can still yield a projected net amount, with its rate unavailable. Unclear switching access and stated restrictions also suppress the rate.

The simulator refreshes a stable hourly fixture set. The view shows expiry on each card and hides the estimated net and rate when its time window closes. The expired example remains visible for comparison with an open window. The unsafe example shows an exclusion and omits pay and time figures. Unsafe speed or long-hours requirements, hazardous conditions, and unknown working conditions cannot generate a projected return. Conditional incentives never contribute to the projected return.

## Read contract and adapter boundary

`GET /api/v1/opportunities?view=history` returns dated records. `view=simulation` requests the simulator, with a history fallback for unavailable access. The authenticated endpoint accepts only the view parameter. The payload separates historical records, offer terms, source, freshness and computed economics. Offers never become ledger records through this view.

The provider-neutral interface lists typed offers within a service-owned authorization boundary. The simulator is the only registered implementation. A platform adapter would require documented offer terms and read permissions, approved credentials and worker authorization before any offer can be labeled authorized. The interface contains no action to accept an offer or switch platforms. It takes no device location. The current adapter uses in-process fictional fixtures, so the comparison has no dependency on an external service or account. [Phase 14 report](phases/PHASE_14_REPORT.md)
