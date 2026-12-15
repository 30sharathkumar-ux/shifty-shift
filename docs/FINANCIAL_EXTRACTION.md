# Phase 08 financial extraction

[Report](phases/PHASE_08_REPORT.md) · [Evaluation set](../demo_data/extraction-v1.json) · [Results](fixtures/extraction-v1-results.json)

## Review a fictional transaction

1. Open **Income → Inbox → Bank statement**, allow the December 2026 period and choose [the review sample](../demo_data/phase08_bank_review.csv). Check the paise and the two descriptions. Queue the statement.
2. Expand **Show evidence**. The ₹520.05 pending settlement cannot be confirmed or corrected into a payment. It can be rejected. The ₹74.09 garage debit has an uncertain purpose.
3. For the debit, choose **Correct classification**. Optionally select **Allow once and suggest**. With the default provider disabled there is no hint. Choose **work expense** only if the bill was for work. Check the stated effect and press **Confirm as work expense**. This creates one expense through the existing ledger. Repeating the file retains that decision.
4. Permission to use the correction in future evaluations defaults off. A worker can confirm without opting in. Disconnecting the source ends eligibility. No background model calls, training or exports run.
5. For a receipt use **Income → Scan**, verify the preview and select **Review in inbox**. Missing dates, invalid precision or competing totals require checking the original and correcting the input. Confirmed entries are never edited by extraction.

## Adapter boundaries

All new queued observations enter the existing [QueueEvent](../backend/app/schemas/jobs.py) boundary. The [normalizer](../backend/app/services/financial_extraction.py) translates each adapter into [financial-v1](../backend/app/schemas/financial_extraction.py). The server persists a snapshot alongside its candidate in the same transaction as evidence and job completion. Old candidates and the original structured fixture import retain their v1 response shape. A direct manual or legacy immediate save retains its original posting path.

| Source | Input and field origin | Limits |
|---|---|---|
| SMS v1 | Existing mobile HDFC, SBI, ICICI and UPI patterns, local date and exact INR string. Only the approved typed selection and fingerprint cross the boundary. | Bank movements with no explicit purpose retain a neutral movement label. Account, reference, counterparty and raw text stay local. No external suggestion. |
| Message v2 and Gmail v1 | Selected full-line fixture or existing approved Gmail subject, sender, label and plain text. | An event identity is distinct from a transaction reference. No arbitrary email body analysis. Gmail remains disabled by default. |
| Payout CSV v2 | Existing header aliases, explicit date, gross, separate bonus and incentive, tip, deduction, optional payout time and supplied reference. | Duplicate financial headings, negative values, excess precision, nonfinal status columns and malformed amounts are rejected. Gross is required. Existing optional monetary columns default to zero. |
| Document v2 | Pasted text, bounded selectable PDF or approved OCR transcription. Controlled merchant names and input medium can accompany the worker-selected fields. Explicit receipt date and amount are required. | Document metadata describes the selection and carries no verification upgrade. The original media and arbitrary prose stay out of the queue. |
| Settlement via document v2 | Required explicit base, incentives, bonuses, tips, deductions and earned date. Expected net, when supplied, must agree. | The historical incentive projection includes bonuses. The snapshot separates them exactly. An expected payout time cannot precede earnings. |
| Statement and simulated AA v2 | Existing Indian statement CSV and selectable PDF columns, or consent-scoped mocked deposits. The account identity, value date, supplied reference and running and available balances remain on the candidate and its evidence. | Only a recognized platform in a memo is exposed as counterparty. A reported available balance is a separate observation. No production institution verification. |

The classifier runs after parsing. A bank label must be unique and compatible with the observed direction. Status columns and narration are checked before applying purpose rules. The representation keeps original event facts, parser version, source field paths, controlled review reasons and the original classification. The observation ID, source identity, supplied references, account key, dates, exact amount and direction are available for a future matching service. No cross-origin matching occurs.

| Label | Ledger effect after explicit confirmation |
|---|---|
| Gig earnings | One earning with original components. Pre-deduction amount equals base plus incentive plus bonus plus tips. Planned net subtracts deductions. No receipt is inferred. |
| Gig payout or ordinary income observed as a credit | One received-payment event with received time. An ordinary receipt is categorized as Other income. Neither adds a second earning. |
| Work or personal expense, insurance premium | One expense with work, household or financial obligation classification, respectively. |
| Internal or savings transfer, neutral movement | One transfer. The savings category and neutral movement remain distinguishable. |
| Refund, reversal, loan proceeds, loan repayment | Independent events. No automatic reversal of projections or recognition as earnings. |
| Failed, pending or pending settlement | Review or reject. Confirmation and reclassification into a payment are blocked. |
| Unknown or contradictory purpose | Confirmation is blocked. A direction-compatible worker correction is possible for eligible observations. Unsafe or negated text stays blocked. |

Corrections only affect purpose. Wrong source amounts, dates and component mismatches require correction at input. Review locks pending version 1 and writes a terminal decision at version 2. A repeated identical review returns the original transaction. Conflicting changes fail with 409. Same-origin bank replay compares original extraction fields even after a correction. Generated CSV and document keys remain internal deduplication data for legacy earning projections. They are excluded from normalized references.

## Optional assistance and privacy

`POST /api/v1/inbox/candidates/{id}/suggest` accepts only `{"allow_external_processing":true}` on an active synthetic bank connection. The service checks worker ownership, grant, expiry, pending state and retention. Eligibility requires a deterministically unclassified memo composed entirely of up to eight approved public words. Prompt input is a sorted set of those words, direction and allowable labels. The model never receives the file, free-form memo, name, amount, balance, date, reference or account. The adapter has no tools. A strict response has exactly one allowed classification and one supplied cue. Extra fields, invalid directions, unavailable providers, invalid JSON or timeouts leave the original candidate unchanged. A hint never selects a correction or writes a transaction.

The pre-existing image OCR path requires separate per-image permission. It sends the selected image to the configured vision provider. Only a bounded string under `raw_text` is accepted, then the deterministic parser checks the transcript. No model-reported confidence or tool output is used. A missing provider with no readable text returns 503. Images can contain private data that cannot be detected before OCR. Select only a cropped, fictional receipt with no private information. [Image handling](SHARED_DOCUMENTS.md)

`POST /api/v1/inbox/candidates/{id}/review` still accepts the existing decision and version. Optional fields are `correction` from the candidate's permitted labels and `allow_evaluation` as a strict boolean. The decision record retains the original label, chosen label, time and permission. The local evaluation reader returns only the parser version and label pair for explicitly opted-in, confirmed, unexpired evidence on an active consented connection. Evidence access ends after 30 days. The benchmark never reads worker corrections.

## Confidence and evaluation

Confidence bands describe evidence support. **Supported** requires a recognized, direction-compatible result with no outstanding review reason. **Review** flags missing references, unspecified purpose, an expected payout or a worker-selected document needing comparison. **Abstain** blocks ordinary confirmation on unresolved status or classification. All bands require worker review. No band is a calibrated probability.

The legacy document preview number is the fraction of defined checks met, rounded to two decimal places. A receipt or screenshot checks positive labeled money, an explicit valid date and one matched category or source. Image transcription adds an unmet original-verification check. Settlement checks cover component completeness, earned date, equality with supplied payout, deterministic text origin and resolved platform. No platform is resolved at settlement preview. The interface labels the percentage as checks. Client-supplied legacy scores cannot remove server review constraints.

Run `python -m scripts.evaluate_extraction` from backend with Node 22 or 24 on PATH. The runner uses a fresh in-memory SQLite store, the actual mobile SMS parser, mocked Gmail metadata and body, statement and document text parsers, fixture AA and the same constrained suggestion validator as the API. The v1 set contains 54 synthetic template cases held apart from application regression examples. Some providers have fixed grammars or fixture responses. This is a small synthetic benchmark with shared format families. Keep future tuning data separate and version new holdouts. The mock has fixed cue responses independent of case IDs and expected labels. No paid model was called.

Each gold field is compared exactly after normalization, including paise and the Kolkata transaction day. Precision divides correct non-null predictions by non-null predictions. Recall divides by non-null gold values. Accuracy includes expected absence. Only explicitly annotated fields are scored. The multiclass matrix uses actual rows and predicted columns. Macro F1 excludes the reject class. Rejection accuracy measures valid versus rejected across all inputs. Reliability is empirical label agreement within each evidence band. Suggestions are scored separately, without changing the underlying status. The JSON report contains all counts, errors, labels, per-source results and the dataset SHA-256.

Timings include parsing and normalization plus local mock execution where eligible. The harness warms the ORM and parsers, adds measured on-device parser time for SMS and excludes Node process launch, transport, queue polling, human review and PDF decoding. The model estimate divides combined prompt and response characters by four and rounds up. These values do not predict live model performance, latency or cost.
