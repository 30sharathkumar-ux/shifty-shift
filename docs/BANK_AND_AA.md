# Phase 07 bank statements and simulated Account Aggregator

Open **Income → Inbox → Bank statement** and allow statement import for a transaction date range. Choose a fictional UTF-8 CSV or text-based PDF, check the preview, queue the statement and confirm each candidate. The sample uses dates in December 2026. Revocation is available in the same panel. An inconsistent statement cannot be queued. A row that cannot be classified can be rejected. [Sample CSV](../demo_data/phase07_bank_statement.csv)

## Supported input

The first line identifies a fictional deposit account, for example `Account: DEMO-INDIA-SAVINGS ****4455`. Use a unique, stable `DEMO-` account alias and the same four-digit mask in overlapping exports. The parser accepts comma-separated data in CSV or pipe-separated rows in selectable PDF text. CSV supports quoted fields and a BOM. PDF shares the Phase 06 isolated text reader. Use one row per transaction, up to 100 rows, in ascending posting order. Limits are 64 KiB for CSV, 4 MiB for PDF and 16 KiB of extracted PDF text.

Required columns have aliases for transaction date, narration and reference, plus either debit and credit columns or amount and direction columns. Optional columns include value date, running balance, available balance and currency. The accepted currencies are INR only. Dates use ISO or day-first format with a four-digit year. References are mandatory for queueing in this phase. Export lines without reliable identifiers require correction rather than amount-based matching. Fixtures can use opening and closing balance lines around the table. For example, `Opening balance: 1000.05` and `Closing balance: 1800.35`.

Amounts and balances use Decimal and reject values with precision finer than paise. Consistency checks compare opening plus credits minus debits against closing and verify each reported running balance. Available balance stays a separate observation. A partial check means one or both boundary balances were unavailable. The parser rejects credential terms, unmasked account headers and malformed rows and redacts long numbers, URLs and address-like narration before queueing. Use only fictional input. The original file is read again on approval and must produce the preview fingerprint. The queue only holds normalized fields.

## Identity and review

The identity includes the evidence channel, stable synthetic account key, normalized reference and direction. Repeated or overlapping statements reuse matches within the same origin. Different references remain separate even when dates and amounts match. The date, amount or economic classification changing behind a reused identity causes the whole job to stop with a conflict. Non-material narration and balance annotations retain their first observed values. Cancelled or expired grants cannot post. Renewal may stage a fresh unconfirmed observation where the old candidate was still pending. Confirmed and rejected identities are retained so renewal cannot post or resurrect them.

[Phase 08 review](FINANCIAL_EXTRACTION.md) adds optional suggestions for restricted ambiguous descriptions and explicit corrections. Failed and pending rows cannot be confirmed. Insurance premiums, savings transfers and other income receipts have distinct labels.

The Phase 07 fixture classifier distinguishes received gig payouts, refunds, internal transfers, loans, repayments, reversals, work expenses and personal expenses. Ambiguous or pending/expected rows abstain and cannot be confirmed. Confirmed bank expenses use existing expense projections. Refunds, transfers, loans, repayments and reversals are separate ledger events without earning or expense projections. A gig receipt sets a received timestamp and leaves the expected settlement date empty. The Phase 06 delivery statement remains the source of its separate earning and expected payout. Cross-origin matching is intentionally left for the reconciliation phase. Bank row references, posting and value dates, account keys, direction and exact amounts are retained as structured evidence for future reconciliation and settlement matching.

## Simulated consent and fetch

**Simulated Account Aggregator** starts a pending deposit-transaction grant for an explicit date range. Approve the simulated request to activate it for one hour. Unapproved requests expire after 15 minutes. The first retrieval returns a partial mocked response. A second retrieval completes the sample. The adapter validates the response's worker, grant, account and transaction range. Revocation stops fetch and confirmation and cancels queued work. The fixture adapter never makes network calls. Both channels produce synthetic-mode ledger records with imported verification. Evidence distinguishes uploaded statements from simulated AA responses. Neither label represents authenticated financial-institution data.

| Operation | API under `/api/v1` |
|---|---|
| Read or initiate scoped access | GET or POST `/bank/connections/{channel}` |
| Activate simulated deposit consent | POST `/bank/mock-consents/{connection_id}/approve` |
| Preview or queue the same file | POST `/bank/statements/preview` or `/bank/statements/queue`. Queue also requires the connection, fingerprint and an idempotency key. |
| Fetch one simulated page | POST `/connections/{id}/sync` with an idempotency key |
| Review candidates or revoke | Existing inbox review, connection revoke and consent revoke routes |

## Production prerequisites

Reviewed the RBI master direction and ReBIT technical material on 14 December 2026. The RBI framework defines an Account Aggregator as a registered NBFC-AA for this role, a Financial Information Provider as an eligible source such as a participating bank, and a Financial Information User as an entity registered with and regulated by a financial-sector regulator. Establish the roles and data-handling authority with an eligible regulated FIU and approved AA before connecting a real account. ShiftShield has no production AA transport or partner authorization. [RBI NBFC-AA Directions, 2025](https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12936)

The AA obtains explicit customer consent. Its consent artefact specifies data, purpose, recipient, notification and validity. It must support auditable expiry and revocation, including the applicable partial withdrawal flow. The FIP verifies the artefact and securely transmits signed data for delivery to the intended FIU. The AA role excludes collecting bank authentication credentials or hosting the customer's financial information. Treat financial information as scoped to the approved purpose and recipient. [RBI consent and data-sharing requirements](https://rbi.org.in/Scripts/BS_ViewMasDirections.aspx?id=12936)

Before production, agree the current ReBIT version and onboarding, permitted deposit schema and field scope with the partners. Implement verified consent and notification handling, signed/encrypted exchanges, key rotation, traceability, data minimization and retention, and revocation propagation. Test invalid, expired, partial and revoked responses in an authorized sandbox and complete partner and compliance reviews before enabling live access. ReBIT publishes separate AA, FIP and FIU specifications and client standards. The local interface models the lifecycle without representing those wire protocols. [ReBIT specifications and notices](https://api.rebit.org.in/) · [ReBIT AA API](https://api.rebit.org.in/spec/aa)
