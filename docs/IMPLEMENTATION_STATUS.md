# ShiftShield implementation status

**Updated 15 December 2026 · Phases 23–29 Complete (Synthetic Sandbox & Staging Ready; G4–G6 Gated)**

Baseline revision `449601e2c8420d487478f23a630ec067f71db8ed` comes from the archive comment. All 116 archived files matched the local source. Project history was unavailable in the extracted directory.

| Phase | State | Evidence |
|---|---|---|
| 00 · Reproducible baseline | VERIFIED with known failures | [Audit and reproduction steps](BASELINE_AUDIT.md), [stack ADR](adr/0001-stack.md) |
| 01 · Security, auth and configuration | VERIFIED locally | [Authentication decision and endpoint contract](adr/0003-worker-authentication.md), [security tests](../backend/tests/test_auth_security.py) |
| 02 · Data model and canonical ledger | VERIFIED locally | [Ledger ADR](adr/0002-canonical-ledger.md), [contracts and recovery](data-contracts.md), [fixtures](fixtures/ledger-v1.json) |
| 03 · Universal inbox and durable ingestion | VERIFIED locally | [Demo, API and recovery](INBOX.md), [inbox UI](fixtures/inbox-review.png), [queue tests](../backend/tests/test_ingestion.py) |
| 04 · Gmail connector | VERIFIED with mocks · feature disabled | [Staging setup and contracts](GMAIL.md), [mocked contract tests](../backend/tests/test_gmail_connector.py) |
| 05 · Selected SMS and local extraction | IMPLEMENTED · Android device validation pending | [Preview, privacy and Android build](SELECTED_SMS.md), [fictional parser fixtures](../mobile/tests/bankAlerts.test.mjs) |
| 05.1 · Financial integrity and engineering stabilization | VERIFIED locally · native runtime blocked | [Report and commands](phases/PHASE_05_1_REPORT.md), [known issues](KNOWN_ISSUES.md) |
| 06 · Shared receipts and delivery settlements | VERIFIED locally · Android device validation pending | [Document import and limits](SHARED_DOCUMENTS.md) |
| 07 · Bank statements and Account Aggregator | VERIFIED locally · offline synthetic adapter | [Phase report](phases/PHASE_07_REPORT.md), [integration documentation](BANK_AND_AA.md) |
| 08 · Financial extraction and classification | VERIFIED locally · simulated assistance | [Phase report](phases/PHASE_08_REPORT.md), [extraction contract](FINANCIAL_EXTRACTION.md) |
| 09 · Cross-source reconciliation | VERIFIED locally · synthetic data | [Report and commands](phases/PHASE_09_REPORT.md), [review and allocation guide](RECONCILIATION.md) |
| 10 · TrustLedger evidence and provenance | VERIFIED locally · synthetic data | [Evidence guide](TRUST_LEDGER.md), [completion report](phases/PHASE_10_REPORT.md) |
| 11 · True earnings and expense intelligence | VERIFIED locally · synthetic data | [Accounting guide](RECORDED_ACTIVITY.md), [completion report](phases/PHASE_11_REPORT.md) |
| 12 · Settlement tracking and discrepancy detection | VERIFIED locally · synthetic data | [Settlement guide](SETTLEMENTS.md), [completion report](phases/PHASE_12_REPORT.md) |
| 13 · Historical gig profitability and work sessions | VERIFIED locally · synthetic data | [Profitability guide](PROFITABILITY.md), [completion report](phases/PHASE_13_REPORT.md) |
| 14 · GigFinder and authorized opportunities | VERIFIED locally · simulated and historical | [GigFinder guide](GIGFINDER.md), [completion report](phases/PHASE_14_REPORT.md) |
| 15 · Income and expense forecasting | VERIFIED locally · synthetic and causal backtest | [Forecasting tests](../backend/tests/test_forecasts.py), [migration 0012](../backend/alembic/versions/0012_forecasts.py) |
| 16 · Financial digital twin and what-if simulation | VERIFIED locally · deterministic stress & replay | [Phase 16 tests](../backend/tests/test_phase16_twin_and_scenarios.py) |
| 17 · Worker-controlled income passport | VERIFIED locally · redacted & revocable share | [Passport tests](../backend/tests/test_passport.py), [migration 0013](../backend/alembic/versions/0013_income_passports.py) |
| 18 · Credit readiness and partner workflow | VERIFIED locally · sandbox & consent gated | [Phase 18 tests](../backend/tests/test_phase18_credit_readiness.py), [migration 0014](../backend/alembic/versions/0014_partner_applications.py) |
| 19 · Insurance and claims | VERIFIED locally · idempotent claims & expiry | [Phase 19 tests](../backend/tests/test_phase19_insurance_claims.py), [migration 0015](../backend/alembic/versions/0015_insurance_claims.py) |
| 20 · Adaptive savings and financial runway | VERIFIED locally · Decimal runway & zero auto-debit | [Phase 20 tests](../backend/tests/test_phase20_savings_runway.py) |
| 21 · Fraud protection and grievance trust | VERIFIED locally · ScamShield eval & persistent cases | [Phase 21 tests](../backend/tests/test_phase21_fraud_and_grievance.py), [migration 0016](../backend/alembic/versions/0016_grievance_cases.py) |
| 22 · Secure MCP server | VERIFIED locally · 14 read-only MCP tools & auth | [MCP contracts](mcp-contracts.md), [Phase 22 tests](../backend/tests/test_phase22_mcp_server.py) |
| 23 · LangGraph and MCP integration | VERIFIED locally · constrained MCP adapter & abstention | [Copilot MCP adapter](../backend/app/mcp/copilot_adapter.py), [Phase 23 tests](../backend/tests/test_phase23_langgraph_mcp.py) |
| 24 · Multilingual complete financial journeys | VERIFIED locally · en/kn/hi/ml & ambiguity clarification | [Multilingual journeys](../backend/app/services/multilingual_journeys.py), [Phase 24 tests](../backend/tests/test_phase24_multilingual_journeys.py) |
| 25 · Frontend integration and usability | VERIFIED locally · reusable financial cards & web export | [Mobile panels](../mobile/src/screens/), [Phase 25 tests](../mobile/tests/phase25Integration.test.mjs) |
| 26 · Background jobs and notifications | VERIFIED locally · durable DB leases & lock-screen privacy | [Notification service](../backend/app/services/notifications.py), [migration 0017](../backend/alembic/versions/0017_background_notifications.py), [Phase 26 tests](../backend/tests/test_phase26_jobs_and_notifications.py) |
| 27 · Full regression and AI evaluation | VERIFIED locally · synthetic eval_v1 & Decimal boundaries | [Evaluation report](evaluation.md), [Phase 27 tests](../backend/tests/test_phase27_regression_and_eval.py) |
| 28 · Privacy, security and regulatory review | VERIFIED locally · cross-worker sweep & G4–G6 gated | [Security & privacy review](security-and-privacy.md), [Phase 28 tests](../backend/tests/test_phase28_security_privacy.py) |
| 29 · Deployment and production readiness | VERIFIED locally (staging/sandbox) · separated worker & metrics | [Operations runbook](operations.md), [worker entrypoint](../backend/app/worker.py), [Phase 29 tests](../backend/tests/test_phase29_operations.py) |

## Physical Android QA · 15 December

The generated Android project, USB runtime configuration and separate synthetic QA database are prepared. Expo prebuild and host service checks passed. Full native compilation and physical-device checks remain blocked by the installed tools, available storage and the absent USB device. [Android Studio setup](qa/ANDROID_STUDIO_SETUP.md) · [Phase 00–14 test matrix](qa/FEATURE_TEST_MATRIX.md)

## Phases 23–29 · 15 December

- **Phase 23:** Added `backend/app/mcp/copilot_adapter.py` enforcing per-intent read-only MCP allowlists, strict argument validation, untrusted payload sanitization, model-independent Rupee formatting, evidence reference extraction, and failure abstention inside `copilot.py`.
- **Phase 24:** Added `backend/app/services/multilingual_journeys.py` supporting `earning_summary`, `settlement_dispute`, `coverage_lookup`, `savings_runway`, and `clarify_ambiguous` across `en`/`kn`/`hi`/`ml` and code-switched inputs.
- **Phase 25:** Integrated typed client APIs and reusable accessible panels (`SavingsRunwayPanel.tsx`, `CreditReadinessPanel.tsx`, `InsuranceClaimsPanel.tsx`, `TrustDashboardPanel.tsx`) into `PlanScreen.tsx` and `ProfileScreen.tsx`.
- **Phase 26:** Added migration `0017_background_notifications` (`scheduler_leases`, `notification_preferences`, `worker_notifications`), atomic DB-leased sweep (`notifications.py`), quiet-hour/consent/daily-cap controls, amount-redacted default lock-screen notifications, and `/briefing/{preferences,notifications,sweep}` endpoints.
- **Phase 27–29:** Added synthetic evaluation report (`docs/evaluation.md`), cross-worker isolation & security review (`docs/security-and-privacy.md`), and production deployment topology (`docker-compose.yml` app profile with `migrate`/`api`/`worker`, `/health/metrics`, `backend/app/worker.py`, `docs/operations.md`). Production gates G4–G6 remain explicitly gated until external legal, partner, and operational sign-off.

## Phase 22 · 15 December

Added `backend/app/mcp/` (`auth.py`, `finance_server.py`) using the official `mcp` Python SDK (`MCPServer` 2.3.0) exposing 14 strictly read-only Finance tools backed by shared domain services, session-token authentication, `mcp:read` scope checks, cross-tenant/worker-selector rejection, timeouts, response size limits, and sanitized audit events.

- 167 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite.

## Phase 21 · 15 December

Added `grievance_cases` (`0016_grievance_cases`), expanded `scamshield.py` with fake payment confirmation & callback-impersonation rules, secret redaction on matched snippets, and `evaluate_scamshield_benchmark`, plus `GET /api/v1/trust/dashboard`, `GET/POST /api/v1/trust/cases`, `POST /api/v1/trust/cases/{id}/escalate` (worker-confirmed official channels), and `verify-resolution`.

- 165 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite. Alembic `upgrade head` and `alembic check` passed at `0016_grievance_cases`.

## Phase 20 · 15 December

Added `savings_runway.py` and `/api/v1/savings/runway` (`GET` and `POST /plan`) computing exact Decimal reserve runway days (`₹4,500 / ₹450 = 10.00 days`), handling unknown/zero denominators safely, disclosing unpaid obligations separately, providing flexible weekly contribution bands, and keeping `transfers_executed=False` and `automatic_debits_enabled=False`.

- 163 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite.

## Phase 19 · 15 December

Added `insurance_policies` and `insurance_claims` (`0015_insurance_claims`), `GET/POST /api/v1/coverage` (expiry tracking, duplicate coverage warnings, unverified benefit discovery with `auto_enrolled: false`), `GET/POST /api/v1/claims` (idempotency-key replay preventing duplicates, separate evidence and partner submission consent gates), and `POST /api/v1/claims/{id}/escalate`.

- 162 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite. Alembic `upgrade head` and `alembic check` passed at `0015_insurance_claims`.

## Phase 18 · 15 December

Added `partner_applications` (`0014_partner_applications`), `GET /api/v1/partner-applications/readiness` (documented income variability, 30d surplus, missing evidence, zero protected-trait/raw-SMS scoring, live lending disabled), `POST /api/v1/partner-applications` with separate consent and disclosure validation, and `POST /api/v1/partner-applications/{id}/withdraw` revoking linked consent.

- 160 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite. Alembic `upgrade head` and `alembic check` passed at `0014_partner_applications`.

## Phase 17 · 15 December

Added `income_passports` (`0013_income_passports`), `GET /api/v1/passport` preview reconciled strictly to Phase 11 `recorded-activity`, `POST /api/v1/passport` explicit worker-reviewed export with purpose, expiry, redacted `.txt`/`.csv` downloads, `POST /api/v1/passport/{id}/revoke`, `GET /api/v1/passport/share/{share_token}` (410 Gone when expired or revoked), and `PassportPanel` in `IncomeLedgerScreen.tsx`.

- 158 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite. Alembic `upgrade head` and `alembic check` passed at `0013_income_passports`. Mobile `tsc --noEmit`, 33 unit tests, and Expo web export (340 modules) passed.

## Phase 16 · 15 December

Enhanced `digital_twin.py`, `scenarios.py`, and `income_shock.py` with reduced-demand / no-income (`100%`) stress tests, pending settlement inflows with payout-delay shifts, net-earnings projections, recorded-reserve protection status, missing-obligation warnings, hypothetical labels, explicit non-harmful-work guardrails, and deterministic `POST /api/v1/scenarios/runs/{run_id}/replay` without mutating ledger rows. Updated `PlanScreen.tsx` with `-50% Demand` and `No Income (100%)` chips and protection/net-earnings display.

- 156 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite. SQLite Alembic `upgrade head` and `alembic check` passed at `0012_forecasts`. Mobile `tsc --noEmit`, 33 unit tests, and Expo web export (339 modules) passed.

## Phase 15 · 15 December

Added `forecast_runs` (`0012_forecasts`), causal walk-forward backtesting (`naive_median`, `weekday_median`, `exponential_smoothing`, `seasonal_weekday_blend`), quality-adequacy disabling, sparse-history fallback, work-expense forecasting, separate pending settlements and scheduled obligations, `/api/v1/forecasts` GET/POST/{run_id} endpoints, and `ForecastPanel` in Plan.

- 151 backend tests passed (`-W error`) with two PostgreSQL-only skips on SQLite. SQLite Alembic `upgrade head` and `alembic check` passed at `0012_forecasts`. Mobile `tsc --noEmit`, 33 unit tests, and Expo web export (339 modules) passed. PostgreSQL 17 dedicated test run pending.

## Phase 14 · 14 December

GigFinder in Plan separates recorded historical estimates from fictional opportunities. Simulated rates account for work costs, waiting and switching, with identified incentive terms and an expiry cutoff. Unsafe conditions and missing inputs suppress unsupported rates. The only offer provider running is the local simulator. [Comparison and adapter contract](GIGFINDER.md)

- 146 backend tests passed with two PostgreSQL-only skips. All 60 dedicated PostgreSQL tests passed. SQLite and PostgreSQL matched revision 0011_work_sessions. Each Node runtime passed 33 mobile tests and TypeScript. The Expo web export and Chrome historical, simulator and expiry workflows passed.

## Phase 13 · 14 December

Workers can confirm, correct and remove completed work sessions, enter optional hours and distance, and assign existing work expenses and earnings once. Historical profitability shows the worker's sample coverage, still-unallocated costs, and the observed payout timing. Paired comparisons use shared dates and time bands with matching recorded incentive conditions. [Coverage and rate rules](PROFITABILITY.md)

- 139 backend tests passed with two PostgreSQL-only skips. All 60 dedicated PostgreSQL tests passed. Both engines matched revision 0011_work_sessions. Each Node runtime passed 32 mobile tests and TypeScript. Expo web export and the Chrome work-session and matched-sample workflow passed.

## Phase 12 · 14 December

Income shows tracked platform expectations, posted receipts, reversals and timing. Workers can allocate partial payments, correct terms and compare retained statement deductions and incentives. The profile keeps worker-confirmed local complaint drafts with linked evidence and the next platform contact. [Settlement rules](SETTLEMENTS.md)

- 135 backend tests passed with two PostgreSQL-only skips. PostgreSQL passed 56 dedicated tests and the five settlement tests on rerun. Both database engines matched revision 0010_settlements. Each Node runtime passed 32 mobile tests and TypeScript, and the Expo web export and Chrome settlement and grievance workflow passed.

## Phase 11 · 14 December

Home separates earned income, received cash, recorded work costs, net work earnings, personal spending and remaining recorded cash. Figures cover an explicit India-time period and show unknown when the required records are absent. The ledger drill-down shows each transaction's contribution and opens its TrustLedger evidence. [Accounting rules](RECORDED_ACTIVITY.md)

- 130 backend tests passed with two PostgreSQL-only skips. All 51 dedicated PostgreSQL tests passed. Both engines matched migration 0009_trust_evidence. Node 22 and 24 each passed 32 mobile tests and TypeScript. Expo web export and the Chrome fixture and drill-down passed.

## Phase 10 · 14 December

Income Ledger details show redacted amount traces, source trust, extraction confidence, confirmation, mode, retention and decision history. Direct CSV posts identify their import channel. The details screen uses the existing correction and projection workflow. Owners can remove source detail immediately. Expired detail is hidden at the cutoff and cleared in scheduled batches. [Evidence contracts](TRUST_LEDGER.md)

- 127 backend tests passed with two PostgreSQL-only skips. All 48 dedicated PostgreSQL tests passed. Migration head is 0009_trust_evidence with no schema drift on either engine. Both Node runtimes passed 32 tests and TypeScript. The Expo web export and Chrome evidence, correction and removal workflow passed.

## Phase 09 · 14 December

Inbox confirmation now compares observations with posted transactions. Exact scoped matches can share a posting. Ambiguity requires worker review. Workers can link, keep separate, split, merge, move, correct and restore eligible observations. Partial and multi-part receipt allocations use exact amounts with both sides capped. Existing reports keep their original projection boundary. [Phase report](phases/PHASE_09_REPORT.md)

- 123 backend tests passed with two PostgreSQL-only skips. All 44 dedicated PostgreSQL tests passed. Both databases matched head `0008_reconciliation`. Upgrade tests preserved historical financial rows, summaries and Phase 08 evidence. Both Node runtimes passed 32 tests and TypeScript. Expo web export and Chrome review passed.
- The 1,900 synthetic comparisons produced 100 exact matches with no observed false automatic merges. Another 300 of the 500 true pairs could be linked manually. Delayed alerts without references accounted for the remaining 100 missed pairs. [Benchmark](fixtures/reconciliation-v1-results.json)

## Phase 08 · 14 December

Queued SMS, messages, Gmail, CSV, receipts, documents, settlements, statements and simulated deposits share a versioned extraction snapshot. Explicit confirmation can include a scoped classification correction. Only eligible ambiguous bank memos have an opt-in model suggestion path. The existing ledger remains the posting authority. [Report and commands](phases/PHASE_08_REPORT.md)

- 112 backend tests passed with two PostgreSQL-only skips. All 35 dedicated PostgreSQL tests passed. Both engines matched head `0007_extractions`. Historical projection and summary comparisons passed. Both Node runtimes passed 30 tests and TypeScript. Expo web export and Chrome review workflows passed.
- Among 41 valid fictional cases out of 54 inputs, deterministic classification matched 35 and the mocked hybrid matched 39. Both preserved every valid amount and rejected 13 invalid inputs. No live AI, Gmail, OCR or AA verification. Android runtime remains deferred.

## Phase 07 · 14 December

Bank statement CSV and text PDF previews validate paise and running balances. Reviews deduplicate by origin, account, reference and direction. Confirmed delivery credits record receipt separately from expected settlement and from earnings. Scoped mock AA consent covers initiation, approval, partial retrieval, expiry and revocation. Both paths reuse the durable inbox and existing schema. [Phase report](phases/PHASE_07_REPORT.md)

- 103 backend tests passed on SQLite, with two PostgreSQL-only skips. Node 22 and 24 each passed 28 mobile tests and TypeScript. Expo web export and Chrome workflow passed. Native verification remains deferred. No production AA connection was enabled.
- Disposable PostgreSQL 17.12 passed all 26 queue, shared-document and bank tests. SQLite and PostgreSQL reached `0006_gmail_oauth` with no schema drift.

## Phase 06 · 14 December

Scan accepts selected receipt text, images and text PDFs. Delivery settlement previews separate base earnings, incentives, bonus, tips, deductions and expected payout. Inbox review retains confidence and planned payout information. A separate payment receipt records actual receipt. External image OCR requires explicit approval per selected file. The optional WhatsApp Business webhook was omitted. [Import workflow and limits](SHARED_DOCUMENTS.md)

- The backend passed 94 tests with warnings treated as errors. Two PostgreSQL-only tests were skipped by the default SQLite run. Mobile passed 26 tests, TypeScript and the Expo web export. SQLite reached `0006_gmail_oauth` with no schema drift.
- Disposable PostgreSQL 17.12 passed all 17 ingestion and shared-document tests, including both lock-specific cases, with schema checks through `0006_gmail_oauth`.
- Chrome verified image staging and discard without an extraction request, settlement paste, confidence display in the inbox, queuing and confirmation. OCR provider behavior used a mock. Native Android builds and runtime verification were deferred.

## Phase 05.1 · 14 December

Plan and Home use the same server calculation. Expected income starts at zero for the selected period, cash preserves paise and editing hides stale results. Bill and reserve refreshes retain the updated response. Three duplicate schema declarations were removed with an identical generated OpenAPI hash. The queue now accepts generated CSV fingerprints containing long digit sequences while keeping supplied-reference checks.

- Python 3.12.16 with warnings as errors passed 91 cases. Two PostgreSQL-only cases skipped in the default suite passed in the separate PostgreSQL 17.12 queue run, which passed all 14 cases. SQLite and PostgreSQL matched migration 0006. All 14 historical fixture rows and four summary comparisons matched.
- Node 22.24.0 and 24.13.0 passed TypeScript and 25 mobile tests each. Node 22 remains the default. Expo web export passed. Chrome verified startup, custom planning, shortfall, return navigation, what-if, twin, bills, undo and inbox. Web SMS checks covered preview, rejection, discard, approval and revocation.
- Android prebuild passed with messaging permission removal markers. The emulator failed its disk check and the online debug build was stopped below 700 MiB free. Native delivery remains blocked. Six moderate npm audit entries remain open. [Details and remediation](KNOWN_ISSUES.md)

## Phase 05 · 14 December

Selected SMS uses one local parser for pasted alerts and opt-in Android plain-text shares. After approval, typed financial fields enter the existing authorized queue. The app uses no inbox permissions. The queue retains source authorization, idempotency and review.

- 23 local parser and share boundary tests passed, including fictional HDFC, SBI, ICICI and UPI formats and exclusion of OTPs, spam and balance-only messages.
- 88 backend tests passed with warnings treated as errors. The new contract test verified strict upload validation, worker isolation, deduplication and revocation.
- TypeScript and Android, iOS and web JavaScript exports passed. Chrome verified local preview, discard, typed approval and revocation against a disposable backend.
- Expo configuration validation covered the native flag and SMS permission removal. The Android emulator failed its disk-space check, so native binary and on-device share delivery remain unverified.

## Phase 04 · 14 December

The Gmail connector uses restricted read-only OAuth, S256 PKCE, one-time state and encrypted refresh tokens. Its queue polls Google history and applies bounded backfill on an expired cursor. Staging requires an approved OAuth app, authenticated fixture worker and dedicated Gmail account. The local deployment keeps Gmail disabled.

- Mocked HTTP contract tests covered wrong accounts and scopes, state expiry and replay, access-token refresh, invalid grants, multi-page backfill, missed changes, duplicate history delivery, filtering and consent revocation.
- The Expo staging web build displayed last sync, failures and disconnect in Chrome with mocked Auth0 and API responses. TypeScript and the default Expo export passed.
- SQLite migration and drift checks passed at `0006_gmail_oauth`. Live Google authorization remains gated on provider approval. Sync uses polling.

## Phase 03 · 14 December

[Revision 0005](../backend/alembic/versions/0005_ingestion_jobs.py) adds durable ingestion jobs. The local synthetic connector, selected-message parser, CSV preview and document preview feed a worker-scoped review queue. Confirmed entries use the Phase 02 posting service. Direct CSV and scan saves remain available.

- Python 3.12 passed all 82 tests with warnings treated as errors, including nine queue cases. SQLite migration, Alembic drift check, dependency check and compilation passed.
- Node 22 passed TypeScript and Expo web export. In Chrome, a disposable database demonstrated transient recovery, a visible permanent failure, message rejection, CSV component review, scan selection and revocation blocking confirmation.
- The running local app opened Income → Inbox against port 8002. All 34 original projection rows and three summary fingerprints matched the backup. The demo queues were empty after validation.

Only synthetic connections are enabled. Phase 03 testing covered SQLite and Chrome. PostgreSQL queue concurrency and native-device behavior remain unverified.

## Phase 02 · 14 December

[Revision 0004](../backend/alembic/versions/0004_canonical_ledger.py) adds six worker-owned tables. Posted events drive the existing earning and expense projections. All current summary readers still use those rows. The new endpoints accept structured synthetic fixtures and explicit review decisions. See the [frontend client](../mobile/src/api/client.ts) and [wire types](../mobile/src/types/api.ts).

| Verification | Result |
|---|---|
| Python 3.12 | 73 tests passed with warnings treated as errors. Compilation and dependency checks passed. |
| [Migration tests](../backend/tests/test_ledger_migration.py) | Fresh SQLite, seeded 0003 and unversioned SQLite passed. All 14 historical rows and four per-worker/period summary comparisons matched. Invalid legacy ownership rolled back and a repaired retry succeeded. Forward-only downgrade guard verified. |
| Isolated PostgreSQL 17.12 | Fresh upgrade and demo seeding produced 34 projections. Seeded 0003 upgrade preserved 14 rows and the same summary snapshots. Authenticated review, receipt, replay and void checks passed. Alembic reported no drift on either database engine. |
| [Contract tests](../backend/tests/test_ledger_contracts.py) | Two-worker API and direct FK isolation, conflicting operation keys, simultaneous confirmations, void history, rejection, revocation, evidence cutoff, ISO offsets and four legacy mutation routes passed. |
| Local demo database | Verified backup before upgrade. Original 22 earnings and 12 expenses matched in both directions. Three profile summaries had identical JSON fingerprints before and after. SQLite integrity and FK checks passed. |
| Mobile and web | TypeScript, a compile check of generated examples against frontend types, and Expo web export passed with Node 22. Local web returned HTTP 200. |

Inbox review UI, connector jobs, physical retention cleanup, transaction matching and settlement allocation are outside this phase. No live financial provider was connected. PostgreSQL validation used disposable local databases.

## Phase 01 · 14 December

The backend now separates the Auth0 exchange from local synthetic login. The server enforces worker-scoped sessions, rejects foreign source and payout references, restricts CORS, throttles requests, assigns request IDs and redacts error and audit data. Configuration lives in [the environment example](../.env.example). The [migration](../backend/alembic/versions/0003_worker_sessions.py) adds worker_identities and worker_sessions. Refresh the local web page to obtain new demo credentials after the switch.

| Verification | Result |
|---|---|
| Python 3.12 · compileall and uv pip check | Compilation passed and all 67 installed packages were compatible |
| Backend · python -m pytest -q --tb=short | 62 passed in 18.23s, including 43 existing cases and 19 new cases |
| SQLite · Alembic | Fresh upgrade passed. A disposable worker survived 0002_worker_prefs → 0003_worker_sessions → 0002_worker_prefs → 0003_worker_sessions. Single head 0003_worker_sessions. |
| Provider fixture | Locally signed RSA tokens, two independent subjects, retry, expiry, scope, wrong audience/issuer, revoked replay and cold key-service failure |
| Local API | All three seeded users returned 200 for their profiles, 204 for logout and 401 on credential reuse |
| Web · Node 22 | TypeScript passed. Chrome loaded Ravi with 16 successful startup calls. Ask AI → 35% Drop returned 200 and what_if_scenario after restoring the missing timedelta import. |

Live Auth0 login and production mobile sign-in remain unverified. The local throttle is per process. Phase 02 added PostgreSQL migration checks.

## Phase 00 evidence from 13 December

- Python 3.12.16 and Node 22.24.0. [63 backend dependency versions](baseline/requirements-win-py312.txt), existing [mobile lockfile](../mobile/package-lock.json). Both installations succeeded.
- Compilation, migration to [0002_worker_prefs](baseline/migrations.json), [43 pytest cases](baseline/pytest.txt), a second clean replay of all 43 cases, TypeScript and Expo web export passed.
- [OpenAPI](baseline/openapi.json) and [route map](baseline/ROUTE_MAP.md) cover 60 operations. [Startup and transcript checks](baseline/smoke.json) record 16 successful startup calls and the failing scenario branch.
- [Splash](baseline/screens/splash.png) · [Onboarding](baseline/screens/onboarding.png) · [Home](baseline/screens/home.png) · [Income](baseline/screens/income.png) · [Plan](baseline/screens/plan.png) · [Ask AI](baseline/screens/ask-ai.png) · [Profile](baseline/screens/profile.png)

## Phase 00 findings

The Ask AI 35% Drop failure was resolved in Phase 01. The supplementary Alembic comparison flagged an index mismatch. Plan showed a different expected-income default from its initial calculation. npm reported six moderate findings. See the [audit](BASELINE_AUDIT.md#findings-to-carry-forward) for reproduction and scope.

Phase 00 added only the files in this record under docs. No application, migration, dependency manifest, test or CI file changed. Payment flows remain mocked. Live integrations, native devices and production readiness remain unverified.
