# Android manual feature test matrix

| Run information | Fill in |
|---|---|
| Date, revision or workspace snapshot | |
| Phone model and Android version | |
| Android Studio version and app build variant | |
| QA database or backup name | |

Replace a dash in the result column with **PASS**, **FAIL**, **MOCKED**, **BLOCKED**, or **MISSING**. Record an observation or redacted log location in the last column. A mocked test can also fail if its fixture behavior differs. The starting statuses below identify known limits for this local environment.

| Phase | Feature and steps | Expected | Result | Evidence or notes |
|---|---|---|---|---|
| 00 | Check host health and Metro status. Open the dev launcher, start the app and visit Home, Income, Plan, Ask AI and Profile. | Healthy loopback services, seeded login and reachable tabs. | — | |
| 00 | In Ask AI, ask `What can I spend?`. Check Home trend, income-shock/status and briefing. In Plan open **What if…?** and **30d Twin**. Use a fictional ₹300 repair and revisit Income. | Summary loads. Scenario data remains separate from posted earnings and costs. | — | |
| 00 | Try transcript simulation with a fictional message. In Ask AI open ScamShield and enter `Urgent fictional message asking for an OTP`. Open Profile linked accounts and review the mock Paytm state. | Transcript reaches the copilot. Scam advice flags the request. Payouts and partner data are labeled sandbox. | — | |
| 00 | Try the Android live microphone and speech playback. | Current live microphone and playback depend on browser APIs or unconfigured speech services. Text and transcript remain available. | MISSING | Native live voice. |
| 01 | In Profile switch from Ravi to Meera and back. Enter a unique fictional source or expense on Ravi before switching. | Meera cannot see Ravi's new record. The local session has a synthetic identity. | — | |
| 01 | Check unauthenticated documents or ledger API with the targeted backend contract tests. Run the mocked production-auth test. | Anonymous protected calls yield 401. Mocked production identity has worker scoping and fixture routes are gated. | — | Production identity is a mocked contract check. |
| 02 | In Income log ₹500.01 earnings and a ₹100.02 fuel expense. From Overview examine the amounts, choose a pay source and use CSV preview. | Amounts preserve paise. One entry per posting. An earned amount and a receipt are separate. | — | |
| 03 | In Income Inbox choose an unused synthetic source, connect it and use **Retry examples → Fail once**. Refresh. Confirm or reject the ₹245.50 fuel candidate. | Retry reaches completion. Only confirm creates an expense. Repeat on a fresh cursor if needed. | — | |
| 03 | Exercise **Permanent failure**, then disconnect the selected spare source and stop imports. | Failed jobs are visible. Revocation blocks new jobs and confirmation. | — | Do this after earlier checks on that source. |
| 04 | Open Inbox for QA Fictional Delivery and examine the ₹125.01 pending observation. Show evidence and review it. | A Gmail parser origin is shown on a synthetic local fixture. Confirmation records one unverified receipt. | — | Mark MOCKED when observed. |
| 04 | Run mocked OAuth/sync/revoke tests. Live Gmail connect and login require the separately gated Gmail web fixture and authorized staging. | The contract tests handle replay, refresh, identity and revoke. The Android QA app has no live Gmail login. | BLOCKED | For the live path only. |
| 05 | Paste the fictional alert from the guide, preview, discard, then verify the rejected OTP. Repeat from another app using Android **Share → ShiftShield**. | The valid preview shows ₹850. A discarded or rejected preview creates no job. The app requests none of the restricted SMS permissions. | — | USB run required for native share. |
| 05 | Approve the valid SMS, refresh Inbox and confirm once. Repeat the same selection on the same connection. | Structured evidence only. Replay reuses identity or asks to reconcile a separate observation. Ledger receipt count does not increase for the same confirmed payment. | — | |
| 05.1 | In Plan change expected income from zero to ₹101.07 and recalculate. Change it again before refreshing. Exercise CSV duplicate preview. | Result corresponds to visible inputs. Paise survive. Earlier plan results clear while inputs differ. Duplicate CSV remains reviewable. | — | |
| 06 | In Income Scan choose **Delivery settlement**, paste the supplied text fixture, then upload or share the supplied selectable PDF. Preview and discard once before approving. | Base ₹1,000, incentives ₹75, bonus ₹20, tips ₹12.50, deductions ₹35 and expected payout ₹1,072.50. Preview and discard have no ledger effect. | — | |
| 06 | Share a fictional PNG/JPEG or PDF from a file app. Try sharing several files or a URL as a negative case. | One supported file stages in Scan. Unsupported input is rejected. OCR without enabled external processing does not call a provider. | — | Live OCR blocked in QA. Optional WhatsApp webhook is MISSING by design. |
| 07 | In Income Inbox choose Bank statement. Grant a period covering 10–12 December 2026, preview the supplied bank CSV, queue it, and repeat. | Credits, debits, refunds and balances remain typed. The repeat does not duplicate confirmed totals. | — | |
| 07 | Choose Simulated Account Aggregator, request and approve consent for a range containing the sample deposits, then retrieve twice. Revoke at the end. | The partial page completes on the second fetch. Revoked access stops sync and review. | — | Mark MOCKED when observed. |
| 08 | Import the supplied bank review CSV under its covered date range. Show evidence on ambiguous entries. Use an explicit correction where offered. | Confidence, reason and field provenance are distinct. Unsupported status cannot post automatically. Accepted correction uses exact amounts. | — | External suggestions unavailable in QA. |
| 09 | In Inbox choose Review matches. In Overview open ledger evidence for both ₹850 credits. Stage an ambiguous same-day example, then choose a link or keep separate. | The seeded two ₹850 payments remain distinct. Their available evidence counts start at three and one. A link adds evidence to the selected payment. | — | |
| 10 | In Income Overview open ledger evidence. Inspect source trust, confidence, mode and timestamps. Remove source details for a disposable synthetic observation. | The audit shows removal. Financial history remains. Synthetic and imported labels remain distinct from verification. | — | Run removal after other evidence tests. |
| 11 | In Home compare earned income, received cash, work costs, personal spending and remaining recorded cash. Open a card and apply an empty date range in Income. | Canonical receipts contribute to cash. Deductions are not charged twice. An empty period shows Unknown for missing inputs. | — | |
| 12 | Use Income Overview → Review settlements. Inspect ₹3,200 expected, ₹2,800 received. Preview and confirm a draft. Link ₹300 and adjust expected to ₹3,100. | Difference moves from ₹400 to ₹100 to ₹0. Corrected state is Adjusted. Profile Help & Support shows the local draft and next authorized contact. | — | No actual complaint is transmitted. |
| 13 | Compare QA Fictional Delivery and QA Fictional Rides in Income Overview. Use the dates covering both seeded sessions. Log a separate session with unknown hours. | Matched rates are ₹100/hour and ₹150/hour. Shared cost ₹35.11 remains unallocated. An attributed session with missing hours leaves its affected overall rate unavailable. | — | |
| 14 | Use Plan → This Week → GigFinder. Open historical estimates, then simulated offers. Inspect the missing, expired and unsafe examples. | History is worker-specific. Fictional ₹900 gross yields ₹276/hour, ₹750 yields ₹440/hour. Incomplete and expired examples withhold rates and the unsafe example omits pay. | — | Mark MOCKED when observed in simulator. |

## Host-side contract commands

From the repository root:

```powershell
npm.cmd --prefix mobile test
npm.cmd --prefix mobile run typecheck
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -q -W error tests/test_auth_security.py tests/test_gmail_connector.py tests/test_ingestion.py tests/test_shared_documents.py tests/test_ledger_migration.py
```

Use the [phone guide](PHONE_TESTING_GUIDE.md) for sample files and result definitions. For earlier detailed acceptance and fixture commands see the [implementation status](../IMPLEMENTATION_STATUS.md).
