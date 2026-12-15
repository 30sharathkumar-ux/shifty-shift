# ShiftShield — Engineering Master Plan

**Build brief for the Astra coding agent | repository-aware expansion | revision 2026-12-13**

> Plan smart. Work secure. Understand every rupee.
>
> This is a proposed engineering specification, not a claim that the listed capabilities have been implemented. Preserve the original README in `docs/BASELINE_README.md` before adopting this document. Keep the Apache-2.0 license and attribution. ShiftShield is an independent project inspired by a Paytm BFSI challenge, not an official Paytm product.

## 1. Mission and scope

Build a financial operating system for adult Indian food-delivery and quick-commerce partners, including people working across Swiggy, Zomato, Blinkit, Zepto and other authorized sources. The core problem is not merely low earnings: workers have fragmented earnings records, variable costs, settlement delays and fragmented protection. Help them understand what they earn, what they retain, what is due, and what protection they already have.

- **Track 3 (primary):** a coordinated bundle across payments, credit, insurance and savings.
- **Track 1 (cross-cutting):** trusted records, understandable scam warnings, verified provenance, consent, accessible grievance handling.
- **Track 2 (cross-cutting):** complete financial servicing journeys in voice and chat in Indian languages.
- **Differentiation hypothesis:** combine cross-platform net-income intelligence, settlement reconciliation and a worker-controlled financial profile with coordinated financial services. Do not assert novelty without competitor review and worker validation.
- Support real engineering depth, not just a demo. Ship incrementally with a fully functional synthetic-data mode and explicit gates for regulated or partner-dependent features. Never solicit real banking credentials, OTPs, or private inbox dumps for development. Financial products and real worker accounts are adult-only in this project; use fictional adult personas in development.

## 2. Instructions to Astra (read before editing)

You are the implementation agent working inside the existing ShiftShield repository. Treat the working tree as authoritative; the ZIP baseline below may be older than the checkout. Do not rewrite the frontend, replace the stack, delete working features, or implement every phase in one change. Inspect existing files and tests, then implement one numbered phase at a time. Use existing services and contracts; if a new abstraction is necessary, document why. Do not overwrite unrelated user changes. Never claim a test passed unless you ran it successfully. Never invent a provider API or silently turn a mock into a live integration.

For each phase:

1. Inspect the current tree, git status, applicable tests, blueprint, API schemas and dependency lockfiles. Identify existing reusable code and report the actual baseline.
2. Write a short implementation plan and record consequential decisions as ADRs in `docs/adr/`. Resolve conflicting requirements explicitly; this document proposes defaults, not permission to circumvent provider restrictions.
3. Implement a small complete vertical slice: migration (if needed), domain service, endpoint, UI integration, authorization, error states and tests. Keep backward compatibility or document a versioned migration.
4. Run targeted tests and full regression gates where feasible. Report exact commands, outcomes and blockers. Do not modify tests merely to hide a regression.
5. Update `docs/IMPLEMENTATION_STATUS.md` with completed scope, files, migration revision, verified outcomes, unresolved risks, and next phase. Commit only the scoped changes if authorized; do not push/deploy without authorization.

**Definition of done for every phase:** functional acceptance criteria pass; no new cross-worker access; no raw secrets or private messages in logs/fixtures; UI has loading/empty/error/offline states as applicable; synthetic and live data remain distinguishable; docs and tests updated; failure/retry/rollback behavior documented. A blocked external integration is marked BLOCKED or SANDBOX, not DONE for production.

## 3. Actual repository baseline

Source: `ShiftShield-main.zip`, archive comment commit `449601e2c8420d487478f23a630ec067f71db8ed`. Static inspection plus compilation and attempted test execution were performed for this specification. Original source was not modified.

| Area | Observed baseline | Action |
|---|---|---|
| Mobile | Expo React Native + TypeScript, `mobile/App.tsx`, seven screens, existing assets/theme | Preserve UX and extend |
| Mobile versions | package.json declares Expo ^58.1.3, React 19.3.0, RN 0.88.2, TS ~6.0.3 | Verify installed compatibility before upgrades |
| API | FastAPI, `/api/v1`, 19 route modules registered in `backend/app/main.py` | Retain |
| Persistence | SQLAlchemy, SQLite dev default, PostgreSQL option; migrations 0001/0002 | Add forward migrations |
| Finance | `financial_engine.py`: net earnings, cash flow, safe-to-spend, trends using Decimal | Single calculation authority |
| AI | `copilot.py` LangGraph workflow; `llm_adapter.py`; deterministic fallback | Modularize gradually; add MCP |
| Voice | `voice.py`, `VoiceCommandDock.tsx`, `wavRecorder.ts`, Sarvam configuration | Retain en/kn/hi/ml; test device capabilities |
| Imports | `csv_import.py`, `document_extractor.py`, existing preview/commit flow | Extend rather than duplicate |
| Planning | `digital_twin.py`, `scenarios.py`, `income_shock.py`, `proactive_briefing.py` | Enhance |
| Trust | `scamshield.py`, `trust_bundle.py`, `audit.py`, consent routes | Strengthen and persist explicit case state |
| Paytm | `integrations/paytm.py`, mock payout mode by default | Preserve mock, no implied live support |
| Auth | HMAC bearer tokens; worker access dependency; development default secret | Harden before real data |
| Runtime | wildcard CORS; SQLite create_all on lifespan; scheduled sweep only updates timestamp | Production fixes |
| CI | Python 3.12, Node 22, Alembic, pytest, npm ci, typecheck, Expo web export | Extend |
| Audit result | Python 3.13.5 / Node 22.16.0 in audit environment; `python -m compileall -q app` passed; pytest stopped importing conftest because `apscheduler` missing | Phase 00 must establish full baseline in supported environment |
| Tests | 14 test files, 43 `def test_` functions; original README claims passing | Not independently confirmed; frontend not built/rendered in this audit |

### Existing files to reuse

- `backend/app/models/tables.py`: Worker, WorkerCategory, IncomeSource, Earning, Expense, Obligation, SavingsGoal, FinancialAlert, ScenarioRun, ConsentRecord, AuditEvent.
- `backend/app/api/deps.py`: `get_current_worker`, `ensure_worker_access`. Use authenticated context, not model-provided IDs, for ownership.
- `backend/app/api/routes/earnings.py`: create/list/delete and CSV import preview/upload-preview/commit. Existing Earning unique constraint covers worker/source/reference, not full cross-channel reconciliation.
- `backend/app/api/routes/`: workers, sources, expenses, obligations, summary, digital_twin, income_shock, scenarios, briefing, copilot, extract, voice, scamshield, consent, paytm, trust, demo, health.
- `backend/app/services/copilot.py`: `run_copilot_query`, `confirm_proposed_entries`. Preserve explicit confirmation for ledger writes.
- `mobile/src/api/client.ts`, `mobile/src/types/api.ts`, `mobile/src/i18n/translations.ts`, `mobile/src/theme/tokens.ts`.
- `mobile/src/screens/`: SplashScreen, OnboardingScreen, HomeScreen, IncomeLedgerScreen, PlanScreen, AskAiScreen, ProfileScreen (all .tsx).
- `ShiftShield_Product_Blueprint.md`, `docs/DEMO_AND_PITCH_GUIDE.md`, `demo_data/`, `.env.example`, `docker-compose.yml`, `.github/workflows/ci.yml`.

## 4. Product modules and desired experience

| Module | Outcome | Current baseline |
|---|---|---|
| GigInbox | Consent-based financial imports from email, selected SMS/receipts, CSV, authorized bank records | Manual CSV/document foundations |
| GigLedger / TrustLedger | Canonical financial events with source evidence, uncertainty and review | Earnings/expense tables; extend |
| GigReconcile | Deduplicate across channels; link earned vs received, partial payouts and reversals | CSV fingerprints only as starting point |
| GigProfit | Actual net work earnings and historical platform comparisons | Existing financial engine |
| GigFinder | Compare authorized gig opportunities or historical estimates; explain switching costs | New |
| GigForecast / GigTwin | Income bands, obligations, shock and what-if simulations | Existing twin and scenarios |
| GigPassport | Worker-controlled exportable income evidence | New |
| GigCredit | Affordability information, transparent partner eligibility and application status | Readiness foundation |
| GigProtect | Coverage inventory, benefits discovery, claims assistance | Readiness foundation |
| GigSave | Flexible goal progress, emergency runway, consented planning | Existing savings and planning |
| GigTrust | Scam warnings, payout disputes, transparent complaint tracking | ScamShield and trust bundle |
| GigVoice / GigMCP | Regional-language read-only tools, grounded answers and confirmed actions | Existing copilot and speech, MCP new |
| GigConsent | Data connections, purposes, revocation, access history | Existing consent/audit foundation |

## 5. Target architecture

```mermaid
flowchart TD
  A[Authorized connectors and user imports] --> B[Consent and privacy filter]
  B --> C[Durable ingestion jobs]
  C --> D[Parser and validation]
  D --> E[Evidence and candidate records]
  E --> F[Reconciliation and review]
  F --> G[Confirmed canonical events]
  G --> H[Existing earning and expense projections]
  G --> I[Settlements and work sessions]
  H --> J[Deterministic financial engine]
  I --> J
  J --> K[FastAPI REST API]
  J --> L[Scoped Finance MCP tools]
  L --> M[Existing LangGraph copilot]
  M --> K
  K --> N[Existing Expo mobile and web UI]
  J --> O[Forecasts and partner sandbox services]
  O --> K
```

Prefer a modular monolith and separate background worker at first. PostgreSQL production, SQLite local/test where compatible, Redis only when justified by durable-job needs. Keep existing Python and TypeScript; use a reproducible Python 3.12 environment matching CI, Node 22, pinned compatible dependency resolutions. Add integrations under `backend/app/integrations/`, domain logic under `services/`, typed schemas under `schemas/`, thin routes under `api/routes/`. Proposed `backend/app/mcp/` for server/tool registration and `backend/app/jobs/` for workers. Do not create microservices unless measured requirements justify them. Separate application REST, background collection and MCP conversational reads; MCP does not monitor inboxes by itself.

## 6. Financial data contract and invariants

Use existing ORM and Alembic migrations. Proposed new entities are design candidates; merge responsibilities where existing entities suffice. Every financial row belongs to an authenticated worker; tenant-scoped unique constraints and foreign-key validation are mandatory.

| Entity | Required data / responsibility |
|---|---|
| DataConnection | worker, provider, scope, consent reference, status, credential reference (encrypted), cursor, last successful sync, expiry |
| IngestionJob | connection, cursor/event id, status, attempts, lease, idempotency key, error category (no private payload) |
| FinancialEvidence | source, external ID, timestamp, content hash, sanitized fields, provenance, parser version, retention deadline |
| TransactionCandidate | direction, amount, currency, occurred time, reference, masked account, merchant/platform, category, confidence, validation errors |
| CanonicalTransaction | stable ID, worker, economic type, amount, currency, status, effective date, review state, evidence links |
| ReconciliationLink | candidate/evidence, canonical ID, match method, explanation, confidence, reviewer, version |
| SettlementRecord | platform, earning period, expected gross, deductions, payable, due date, reference, actual linked receipts |
| SettlementDiscrepancy | expected/actual difference, reason, status, evidence, grievance link |
| WorkSession | platform, start/end, distance if supplied, operating costs, data quality; no continuous location by default |
| OpportunitySnapshot | provider, offered amount, estimated time/cost, incentive conditions, validity, source, simulation flag |
| ForecastRun | data snapshot, model version, horizon, intervals, baseline/error metrics |
| IncomePassport | period, aggregate amounts, verification coverage, consent, expiry, export reference |
| InsurancePolicy / Claim | partner, coverage terms reference, eligibility, dates, status, evidence, official contact |
| PartnerApplication | product type, authorized partner, consent, status and disclosure version; no invented approvals |
| GrievanceCase | category, linked transaction/settlement/claim, status history, responsible institution, escalation, evidence |

**Money rules:** Decimal internally; INR initially; fixed scale and documented rounding; serialize money as decimal strings or integer paise across REST/MCP; never compute finance in floating-point JS or LLM output. Store UTC timestamps, show Asia/Kolkata local day and explicitly document boundary rules. Separate `earned_at`, `payout_at`, `received_at`, observation time. A platform statement represents earned/expected money; a bank credit represents received money. Link, never add them together as income. Separate refunds, reversals, internal transfers, loan proceeds, repayments, tips, incentives and platform deductions. Cash on hand and missing cash expenses must be labeled incomplete. A balance alert is not an authoritative balance. Never assume all credits are wages or all debits are expenses. Allocate shared work costs explicitly or mark unallocated; don't invent per-platform costs.

**Canonical model decision:** choose one source of truth with explicit one-to-one/idempotent projections into existing Earning/Expense. Never sum canonical transactions and their projections. Keep existing confirmed data during migrations. Use append-only corrections/versioned audit events for changes and a reversible merge/split flow. Respect privacy deletion requirements even for audit history: minimize identifiers and define retention.

### Example normalized fixture (fictional)

```json
{
  "schema_version": 1,
  "source": "synthetic_bank_alert",
  "external_id": "fixture-001",
  "amount": "850.00",
  "currency": "INR",
  "direction": "credit",
  "economic_type": "gig_payout_candidate",
  "platform": "Zomato",
  "occurred_at": "2026-12-13T09:30:00+05:30",
  "reference": "DEMO-REF-001",
  "verification": "unverified_alert",
  "mode": "synthetic",
  "review_state": "pending"
}
```

### Trust and matching rules

Use exact authorized provider IDs/references scoped to account and worker first; then candidate blocking by amount/currency/time/direction and normalized merchant; weighted/probabilistic matching only with calibrated thresholds. Same amount alone never establishes identity. Support one-to-many and many-to-one settlement links, split payments, partial payments and reversals. Conflict -> review queue, not automatic merge. Two matching unverified notifications are corroborated, not bank-verified. Only authorized bank/partner evidence qualifies for partner verification. Keep `manual`, `imported`, `partner_verified`, `estimated`, `hypothetical` existing provenance compatible; distinguish provenance from review status and simulation mode.

## 7. Integration feasibility and hard boundaries

| Source | Implementation path | Production gate |
|---|---|---|
| Gmail | Official OAuth, minimal authorized read scope, bounded query, history cursor/push or polling, incremental synchronization | Provider verification, scope/data-use review; test mailbox first |
| Android SMS | Manual selected-message import first; optional native Android local filtering/parse module in custom Expo development build | OS permission and Play policy approval; no silent whole-inbox upload, no permissions workaround |
| iOS/web SMS | User-selected copy/share/import | No general inbox API |
| WhatsApp | User explicitly shares receipt; optional official business-number webhook | No personal inbox access, no unofficial session scraping |
| Bank data | CSV statement import; AA/authorized partner adapter using consented structured records | Regulated eligible FIU/partner and lawful purpose; no password scraping |
| Paytm | Existing sandbox adapter; authorized APIs where contracted | Partner credentials and approval; merchant API is not arbitrary consumer bank history |
| Delivery platforms | User-provided earnings exports/statements; authorized partner feeds; historical forecasts | Live offers/order management only with explicit platform permission/API; no scraping private apps or auto-accepting work |
| Credit | Educational/readiness and sandbox partner status | Regulated lender decides; approved disclosures, affordability, data-use review; no automatic offers or lending from ShiftShield |
| Insurance | Coverage and claim information; sandbox partner adapter | Authorized insurer/distributor; actual policy terms and consent; no automatic policy issuance or guaranteed coverage |
| Savings | Goal tracking and simulations | Banking/authorized partner for actual deposits/transfers; no automatic debits or investments |

Do not access notification streams covertly, use accessibility services to circumvent restrictions, collect OTPs/PINs, automate credentials, or request production secrets in coding-agent chats. No real financial transactions in tests. Do not reuse SMS-derived data for credit eligibility without separate lawful purpose, provider authorization and compliance review. No optimization that encourages speeding, fatigue, unsafe weather exposure or app interaction while riding. Live work suggestions are optional, worker-controlled and available when safely stationary.

## 8. REST and MCP contracts (proposed)

Retain `/api/v1` and existing endpoints. Confirm actual paths from OpenAPI. Extend typed client and schemas together. Endpoints below are proposals; choose consistent naming at Phase 02.

| REST route relative to /api/v1 | Method / purpose |
|---|---|
| `/connections` | GET list; POST initiate consented connection |
| `/connections/{id}/sync` | POST request bounded sync; job ID and status |
| `/connections/{id}/revoke` | POST stop access and apply retention policy |
| `/inbox/imports` | POST selected sanitized fixture/receipt import; idempotency key |
| `/inbox/candidates` | GET paginated review records |
| `/inbox/candidates/{id}/review` | POST confirm/reject/correct; optimistic version |
| `/transactions` | GET canonical records, date/category/provenance filters |
| `/transactions/{id}/evidence` | GET redacted evidence links |
| `/reconciliation/conflicts` | GET review queue; explicit resolution endpoint |
| `/settlements` | GET expected/received/due/overdue records |
| `/settlements/{id}/dispute` | POST confirmed grievance draft/case |
| `/profitability` | GET platform-level net and per-hour estimates, coverage |
| `/work-sessions` | GET/POST worker-confirmed records |
| `/opportunities` | GET authorized or simulated offers, timestamp and constraints |
| `/forecasts` | GET or POST bounded estimate with intervals |
| `/passport` | GET preview; POST explicit export with purpose and expiry |
| `/coverage`, `/claims` | GET coverage; confirmed claim draft submission through authorized partner only |
| `/savings/runway` | GET estimated reserve coverage, missing data flags |
| `/partner-applications` | GET status; confirmed sandbox/authorized application request |

For all requests: authenticated worker derived server-side; no arbitrary worker selector; bounded date ranges and pagination; consistent typed error envelopes; request IDs; retry-safe mutations; validate enums, amounts and ownership; no sensitive values in error bodies. Use explicit `mode` (synthetic/sandbox/live), `as_of`, `coverage`, `warnings`, and `calculation_version` in financial summary responses.

### MCP tools

| Tool | Inputs (authenticated identity implicit) | Output |
|---|---|---|
| `get_daily_financial_summary` | local_date | earned, received, spent, net, coverage |
| `get_net_work_earnings` | start_date, end_date | gross, deductions, costs, net |
| `get_expense_breakdown` | range, category | classified amounts and unallocated costs |
| `compare_platform_profitability` | range | net, work hours, estimates, uncertainty |
| `get_pending_settlements` | range/status | expected, linked receipts, due dates |
| `get_transaction_evidence` | canonical_id | redacted provenance, review status |
| `get_financial_runway` | optional scenario | estimated coverage days, assumptions |
| `get_income_forecast` | bounded horizon | interval, history quality, model |
| `simulate_financial_scenario` | bounded scenario parameters | hypothetical result only |
| `get_savings_progress` | optional goal_id | recorded progress, target, coverage |
| `get_income_passport` | period | redacted summary preview only |
| `get_insurance_coverage` | optional policy_id | coverage status, terms reference |
| `get_disputed_transactions` | range/status | case state, next official step |
| `get_consent_status` | none | scoped connection status |

Start with one logical Finance MCP server, modular tool groups. Use the official Python SDK version compatible with locked dependencies; use local test transport and authenticated streamable HTTP when required. Authenticate every invocation, bind worker identity to trusted server context, audience-check tokens, validate scopes, enforce rate/time/size limits, redact tool output, audit tool name/outcome without raw payload. Never let model-provided identifiers override tenant context. Treat retrieved messages as untrusted data, not instructions; no arbitrary URL fetch, shell, SQL, dynamic tools or broad mailbox access. No financial mutation tools in initial MCP release. Existing REST confirmation flow remains the only ledger-write path; future draft actions require a separate bounded proposal and explicit user confirmation, not a conversational guess.

## 9. UI preservation and accessibility

Keep `mobile/App.tsx`, navigation, theme, illustrations and localization. Integrate incrementally; avoid a parallel web-only frontend. Extend the existing typed API client and API types. Add screens/components only where necessary.

| Existing surface | Additions |
|---|---|
| Onboarding | worker type, optional platform selections, plain-language source permissions, synthetic demo path |
| Home | today earned vs received, work costs, net, personal spend, pending payouts, source freshness, shortcuts |
| Income Ledger | evidence drawer, review inbox, source filter, settlement reconciliation, corrections |
| Plan | historical platform profitability, forecast bands, scenarios, runway, savings goals |
| Ask AI | MCP-grounded voice/chat, evidence links, clear confirmation and uncertainty, human support |
| Profile | connection management, revocation, consent history, export/delete request, language |
| New if justified | opportunity comparison, claims/coverage, income passport, grievance detail |

Support English, Kannada, Hindi, Malayalam from existing translations; test code-switching, screen-reader labels, text scaling, keyboard access on web, low-bandwidth states, accessible contrast and non-color-only status markers. Voice use is stationary and optional. Use clear INR formatting and distinguish estimates from actuals. Do not add manipulative loan promotions, gamified overwork incentives, or misleading guarantees.

## 10. Implementation phases — executable instructions for Astra

Phase numbers below are new roadmap identifiers, not the old milestone numbers used in existing test filenames. Keep the existing tests unchanged unless a documented contract change requires updates. Phases can be parallelized only after their dependencies are satisfied; do not combine unrelated changes into a single unreviewable patch.

### Phase 00 — Establish the reproducible baseline
**Dependencies:** none. **Astra prompt:** Inspect the repository and establish a clean, reproducible development environment. Read `README.md` (or its preserved baseline copy), `ShiftShield_Product_Blueprint.md`, all existing route/schema/model/service files, frontend navigation and CI. Record feature status based on actual execution. Run the commands in section 11. Capture sanitized OpenAPI, migration heads, test results, screenshots of the seven existing screens using fictional users, and a route-to-screen map. Check Git history where available. Create `docs/IMPLEMENTATION_STATUS.md`, `docs/BASELINE_AUDIT.md` and ADRs for stack and canonical ledger choice. Do not change business logic yet.

**Acceptance:** baseline commit recorded; dependency installation either works or exact blocker documented; backend and frontend checks attempted; current functional/mocked/blocked inventory; no existing features removed.

### Phase 01 — Security, auth and configuration
**Dependencies:** 00. **Astra prompt:** Harden `core/config.py`, `core/security.py`, `api/deps.py`, worker/demo routes and `main.py`. Introduce environment-specific config validation, production secret enforcement, restricted CORS, robust token error handling, expiry/revocation/session management and a production authentication adapter using a vetted identity provider. Maintain a separate development-only synthetic login. Gate demo routes and reject cross-worker resource references. Centralize redaction, request ID, throttling and errors. Do not invent real identity verification or implement custom cryptography.

**Acceptance:** invalid/expired/revoked tokens rejected; all new and existing routes enforce ownership; default production secret/demo mode rejected; malformed requests do not cause 500 or leak details; tests cover two independent workers.

### Phase 02 — Data model and canonical ledger contracts
**Dependencies:** 01. **Astra prompt:** Inspect `tables.py`, existing Pydantic schemas and migrations. Implement additive schema changes for connections, evidence, candidates, canonical events and projections from section 6. Define lifecycle state machines and versioned REST contracts. Add a migration from the current head and validate legacy data backfill without changing historical financial totals. Choose how existing Earning and Expense remain compatible. Document monetary representation, timezone semantics and unique constraints. Generate contract fixtures and update typed frontend types.

**Acceptance:** migrations upgrade from fresh DB and a seeded old DB; no silent loss; existing summaries unchanged on equivalent fixtures; tenant constraints and idempotency enforced; downgrade or forward-recovery plan documented.

### Phase 03 — Universal inbox and durable ingestion infrastructure
**Dependencies:** 02. **Astra prompt:** Build provider-neutral connector interface with `sync`, `health`, `revoke` and cursor handling. Implement a synthetic connector and selected-message/CSV ingestion path. Add durable jobs, leases, bounded retries/backoff, dead-letter state, idempotency, payload size limits and privacy filtering. Do not persist unrelated messages. Connect existing import preview/commit and extraction services into the candidate pipeline. Add connection status and inbox review UI.

**Acceptance:** replay same event repeatedly -> one candidate/evidence record; transient failure recovers without duplicates; permanent failure visible; revoke stops subsequent collection and processing; fixtures alone demonstrate end-to-end flow.

### Phase 04 — Gmail connector
**Dependencies:** 03. **Astra prompt:** Implement an official OAuth-based Gmail adapter behind a feature flag, using minimum approved scopes and a dedicated synthetic test account. Use state/PKCE where applicable, encrypted token storage, cursor/history synchronization, bounded backfill and recovery from expired cursors. If push is implemented, authenticate webhook delivery and retrieve changes through official APIs. Filter approved financial sources, parse message content safely, reject OTPs and unrelated mail before persistence or model processing. Do not access an actual worker inbox during development.

**Acceptance:** mocked OAuth and Gmail API contract tests cover expiration, revocation, duplicate push, missed events and backfill; no raw messages in logs; UI displays last sync/error and disconnect; real connector remains disabled until provider approval.

### Phase 05 — Android selected SMS / local extraction
**Dependencies:** 03. **Astra prompt:** First implement paste/share of selected fictional bank alerts and a local parser interface. For a native Android module, document Expo development build requirements and implement only policy-approved, explicitly consented access if eligible. Filter locally; upload only user-approved structured transaction candidates. Support permission denial and revocation; no SMS permission on iOS or web, no accessibility/notification scraping workaround. Keep default build runnable without sensitive permissions.

**Acceptance:** synthetic HDFC/SBI/ICICI/UPI-style variations tested; OTPs, spam, balance-only alerts excluded; no raw inbox collection; native permission flow gated; manual import works on all supported surfaces.

### Phase 06 — Shared WhatsApp receipts and documents
**Dependencies:** 03. **Astra prompt:** Extend `document_extractor.py` to accept user-selected text or image/PDF receipts, with safe file handling, content-type/size validation and review. Optionally add official WhatsApp Business webhook adapter for messages sent to the project's business number; verify signatures and idempotency. No personal inbox access. Normalize OCR results into candidates and preserve source uncertainty.

**Acceptance:** user can import a fictional receipt from share/paste/upload; malformed/oversized files rejected; low-confidence fields require review; webhook replay and invalid signature tests; no private chats fetched.

### Phase 07 — Bank statement and Account Aggregator adapter
**Dependencies:** 03. **Astra prompt:** Build normalized bank statement CSV import with schema mapping, and an interface for authorized structured bank records. Use synthetic AA payloads to model consent initiation, expiry, revocation, retrieval and partial availability. Document regulated partner responsibilities. Do not claim an operational AA integration without approved access. Implement reconciliation-friendly provider IDs and account masking.

**Acceptance:** bank statement fixtures preserve correct dates and amounts; duplicate imports idempotent; revoked/expired consent blocks requests; bank-verified labels assigned only to authorized evidence (synthetic labels stay synthetic); no online banking credential collection.

### Phase 08 — Financial extraction and classification
**Dependencies:** 03; sample inputs from 04–07. **Astra prompt:** Build a hybrid parser registry: deterministic patterns for known formats, constrained model extraction for ambiguous permitted content, Pydantic validation, and abstention. Classify gig payout, ordinary income, work expense, personal expense, transfer, refund, reversal, loan proceeds/repayment, failed/pending events and unknown. Keep amount/date/reference extraction separate from economic classification. Version parsers and retain corrections for evaluation with consent.

**Acceptance:** held-out synthetic templates across multiple sources; field-level precision/recall and classification confusion matrix reported; invalid amounts and unknown types do not silently post; malicious instructions inside messages cannot trigger actions; no OTP/private content sent to model.

### Phase 09 — Cross-source reconciliation
**Dependencies:** 02, 08. **Astra prompt:** Implement exact reference matching, candidate blocking, scored matching with explanations and manual review. Extend existing CSV fingerprint handling. Model multiple evidence records per transaction and partial/multi-part settlements. Provide reversible merge/split/correction, concurrency-safe writes, and idempotent confirmed ledger projection. Use synthetic reference collision cases; benchmark before introducing heavy record-linkage dependencies.

**Acceptance:** three notifications for one ₹850 credit count once; two distinct ₹850 credits remain separate; retries and concurrent confirmation cannot double post; ambiguous matches require review; refunds/reversals and internal transfers have correct economic treatment; legacy ledger totals stay correct.

### Phase 10 — TrustLedger evidence and provenance
**Dependencies:** 09. **Astra prompt:** Implement redacted evidence views and review status for canonical records. Preserve original provenance fields and separately show source trust, confidence, confirmation, mode and freshness. Build transparent corrections and an audit trail with retention/deletion semantics. Expose evidence via typed API and Income Ledger details.

**Acceptance:** every imported financial amount traces to sanitized evidence; synthetic data cannot appear live; unverified alert cannot be promoted to bank-verified without authorized evidence; worker can correct a candidate and see recalculated totals; no cross-worker evidence access.

### Phase 11 — True earnings and expense intelligence
**Dependencies:** 09–10. **Astra prompt:** Extend `financial_engine.py` and summary routes to show earned income, received cash, work costs, net work earnings, personal spending and remaining recorded cash separately. Use existing Decimal functions, explicit dates and completeness flags. Handle tips, incentives, platform deductions and unknown costs without double counting. Add Home cards and ledger drill-down.

**Acceptance:** fictional case gross ₹1,800, work costs ₹500, net ₹1,300, personal expenses ₹300, remaining ₹1,000; exact fixture results; income and payout totals not summed twice; missing costs displayed as unknown; existing financial tests pass.

### Phase 12 — Settlement tracking and discrepancy detection
**Dependencies:** 09–11. **Astra prompt:** Add platform settlement records, due dates, expected amounts and linked received payments. Distinguish pending, partially received, matched, adjusted, overdue, disputed and reversed. Compare deductions and incentive components only where evidence exists. Extend `trust_bundle.py` with persistent grievance linkage and worker-confirmed complaint drafts. Do not label a delay as theft or send external complaints automatically.

**Acceptance:** expected ₹3,200 vs received ₹2,800 displays ₹400 difference with timing/context; partial receipts and later adjustment reconcile; pending before due date is not overdue; correction changes status; complaint has evidence and next authorized contact.

### Phase 13 — Historical gig profitability and work sessions
**Dependencies:** 11–12. **Astra prompt:** Add user-confirmed work sessions and optional distance/cost records. Compute net hourly earnings and net per distance only with adequate denominators. Allocate shared costs using explicit documented method or show unallocated. Compare historical platforms by comparable time windows and sample size; include uncertainty, payout delay and incentive conditions. Keep recommendations observational and worker-controlled.

**Acceptance:** no division by zero; unknown hours produce unavailable rate; comparable data windows and confidence shown; shared costs not duplicated; no universal platform rankings from one worker's records.

### Phase 14 — GigFinder and authorized opportunities
**Dependencies:** 13. **Astra prompt:** Implement provider-neutral opportunity interface and synthetic offer simulator. Compare projected net earnings after work costs, waiting time and known switching/incentive constraints. Clearly label historical estimates versus current authorized offers. Show expiry and source, do not auto-accept jobs or suggest unsafe work. Build platform adapter contracts only for documented partner APIs. A lack of access must result in historical insights or simulated offers, not fake live data.

**Acceptance:** deterministic example with a higher gross offer but lower net hourly result; missing information and stale offers shown; no scraping, auto-switching or hidden location collection; no incentives for speeding, excessive hours or hazardous conditions.

### Phase 15 — Income and expense forecasting
**Dependencies:** 11, 13. **Astra prompt:** Extend `digital_twin.py` and existing forecasting capabilities before adding a model. Compare simple seasonal/weekday median and smoothing baselines, then optionally more advanced models. Use time-ordered backtesting, MAE and interval coverage, no look-ahead leakage. Include missing/irregular records, payout timing and sparse histories. Store model/data snapshot versions. Never treat a forecast as promised income.

**Acceptance:** reproducible backtest; baseline comparison documented; intervals and sample sufficiency visible; sparse-history fallback; model disabled when quality inadequate; no fabricated improvement.

### Phase 16 — Financial digital twin and what-if simulation
**Dependencies:** 15. **Astra prompt:** Enhance existing `digital_twin.py`, `scenarios.py`, `income_shock.py` with net earnings, pending settlements, expenses, obligations and protection status. Add scenarios for days off, repair expense, payout delays and reduced demand, without suggesting harmful work. Separate hypothetical state from actual ledger and explicitly expose assumptions.

**Acceptance:** simulations do not mutate actual transactions; scenario replay deterministic; forecast bands visible; stress tests for no income, negative projected cash and missing obligations; existing Plan screen retained.

### Phase 17 — Worker-controlled income passport
**Dependencies:** 10–13. **Astra prompt:** Generate period-based income summaries with earned/received/net distinctions, source coverage, provenance, missing data and verification status. Add preview, redacted downloadable export, user-approved sharing with purpose and expiry, and revocation where supported. Do not create a permanent universal identity or hidden credit score. Use signed exports only if the trust model and key lifecycle are explicitly documented.

**Acceptance:** passport reconciles to confirmed financial totals; exports exclude raw SMS and unnecessary identifiers; worker reviews before sharing; expired/revoked access fails; synthetic passport clearly marked.

### Phase 18 — Credit readiness and partner workflow
**Dependencies:** 17. **Astra prompt:** Extend existing BFSI readiness logic to show documented income variability and affordability information, not a lender decision. Implement a sandbox regulated-lender interface for eligibility/status disclosures and worker-confirmed requests. Keep actual lending/underwriting disabled pending authorized partner, compliance, fairness and data-use review. Do not use unrelated inbox data or protected traits for scoring; do not promise approvals or promote borrowing to address every shortfall.

**Acceptance:** fictional worker sees transparent assumptions and missing evidence; no real loan can be originated; partner decisions attributed to partner; separate consent and explainability; tests cover affordability inputs, errors and withdrawal.

### Phase 19 — Insurance and claims
**Dependencies:** 10, 12. **Astra prompt:** Build coverage inventory across platform/employer, government and authorized insurance records; store effective dates, eligibility, exclusions reference and source status. Provide benefit discovery, duplicate coverage visibility and claim draft/checklist/status tracking. Extend trust UI for grievance escalation. Use simulated partner responses until authorized; do not guarantee claims or recommend hazardous work because of coverage.

**Acceptance:** fictional policy expiry, unverified benefits and claim states visible; no automatic enrollment or actual claim submission; consented evidence attachments; approved partner submission separately gated; no duplicate claims created by retries.

### Phase 20 — Adaptive savings and financial runway
**Dependencies:** 11, 15–16. **Astra prompt:** Extend SavingsGoal, cash-flow and safe-to-spend services. Estimate reserve coverage from recorded essential outflows and available reserve; show unknown when no reliable denominator. Support flexible goal planning for variable earnings, scenario comparisons and user correction. No automatic debits, investment advice or borrowing prompts. Existing savings products remain sandbox/educational until authorized banking integration.

**Acceptance:** reserve ₹4,500 and daily essentials ₹450 -> 10 estimated days; zero/unknown expenses handled; unpaid obligations shown; no transfer executed; forecast assumptions disclosed.

### Phase 21 — Fraud protection and grievance trust
**Dependencies:** 10, 12, 19. **Astra prompt:** Extend `scamshield.py`, `trust_bundle.py` and consent/audit routes. Use defensive classifiers for suspicious payment confirmations, impersonation and fake financial messages. Communicate uncertainty and safe verification steps through official channels. Persist case status and responsible institution; do not claim recovery or resolution until verified. Add trust dashboard and clear controls.

**Acceptance:** benign and suspicious synthetic messages evaluated; false positives/negatives recorded; no unflagged message labeled guaranteed safe; cases trace to evidence; external reporting requires confirmation and an authorized channel; no secrets or harmful scam instructions in outputs.

### Phase 22 — Secure MCP server
**Dependencies:** 01, 10–12; additional tools as domain phases complete. **Astra prompt:** Build one scoped Finance MCP server with official SDK, tool schemas and authenticated worker context as defined in section 8. Register read-only tools over shared domain services. Add transport configuration, token scope checks, timeout, limits, sanitized audit, explicit tool registry and test client. Do not expose raw mail, unrestricted SQL, or write tools. Pin compatible SDK and document local vs authenticated remote transport.

**Acceptance:** MCP client can discover and invoke daily summary, evidence and settlement tools; outputs equal REST/domain calculations; cross-tenant IDs and unauthorized scopes rejected; prompt injection fixture cannot change permissions; timeout and tool failures handled; no live data required.

### Phase 23 — LangGraph and MCP integration
**Dependencies:** 22. **Astra prompt:** Extend `run_copilot_query` with a constrained MCP client/adapter, preserving existing deterministic fallback, intent routing, UI actions and `confirm_proposed_entries`. Modularize the large copilot file incrementally. Limit allowed tools per intent, validate structured arguments, use model-independent result formatting for amounts, and include evidence references. Treat all retrieved content as untrusted. Maintain provider abstraction and no-key demo mode.

**Acceptance:** daily summary and payout question invoke the correct read-only tools; no hallucinated amount on failure; original voice/navigation/confirmation regressions pass; tests cover malicious content and unauthorized tool requests; no unapproved mutations.

### Phase 24 — Multilingual complete financial journeys
**Dependencies:** 23. **Astra prompt:** Extend existing voice service, translations and Ask AI/VoiceCommandDock for earning summary, settlement dispute, coverage lookup and savings scenario journeys in en/kn/hi/ml. Use structured intent confidence, repeat/confirm ambiguous amounts or dates, and retain keyboard alternatives. Speech and LLM providers are optional and separately consented; send minimal data, handle offline errors, avoid displaying sensitive details without context.

**Acceptance:** scripted multilingual and code-switching fixtures; exact numeric answer grounded in service; ambiguous request clarified; confirmation preserved; no-key fallback works; device microphone permissions and web limitations documented.

### Phase 25 — Frontend integration and usability
**Dependencies:** vertical slices from 03–24. **Astra prompt:** Consolidate all new capabilities into the existing mobile design. Use section 9 as screen mapping, add reusable financial cards, trust indicators, inbox and settlement details. Keep navigation predictable; integrate typed APIs with loading/retry/empty states and localization. Build Expo web and custom development build if needed; use synthetic personas for visual testing. Avoid unrelated redesign.

**Acceptance:** seven original screens continue working; new end-to-end journeys accessible; web and target native build verification recorded; responsive layout, screen-reader labels, contrast and text scaling checks; no fake live status; screenshots stored without sensitive data.

### Phase 26 — Background jobs and notifications
**Dependencies:** 03, 12, 15, 21. **Astra prompt:** Replace timestamp-only scheduled briefing sweep with real durable processing for eligible synthetic/consented workers. Separate API process from scheduler or enforce single elected scheduler. Implement job leases, retries, observability and idempotent notifications. Worker controls quiet hours, categories, channel and opt-out. Do not expose financial amounts on lock screen by default; do not encourage more work through pressure.

**Acceptance:** duplicate scheduler instances do not double send; missed jobs recover; revoked consent cancels future jobs; notification frequency limits; no sensitive content in default push; alerts are grounded and avoid overstating certainty.

### Phase 27 — Full regression and AI evaluation
**Dependencies:** 08–26 as implemented. **Astra prompt:** Add unit/property tests for Decimal and date boundaries, Postgres migration and concurrency tests, connector contract tests, REST/MCP authorization tests, frontend component and end-to-end flows. Build versioned synthetic evaluation dataset; benchmark extraction, reconciliation, forecast and grounded answer quality. Keep existing CI and add reproducible reports. Never tune on held-out test data or cite synthetic performance as real-world accuracy.

**Acceptance:** existing 43 tests preserved or justified migration; all new deterministic fixtures pass; test matrix and metrics in section 12 produced; actual failures logged; no external keys required for CI.

### Phase 28 — Privacy, security and regulatory review
**Dependencies:** 01–27. **Astra prompt:** Threat-model credentials, cross-worker access, prompt injection, webhook forgery, data retention, accidental leakage and provider failures. Review dependencies and licenses, configuration, backups, logging, consent and revocation. Verify current official privacy/financial provider requirements with qualified reviewers before enabling live data. Establish operational incident and vulnerability reporting plans. Do not mark compliance certified merely from this checklist.

**Acceptance:** unauthorized access and cross-worker regression tests pass; critical unresolved risks block live launch; secret scanning and dependency reports documented; data export/deletion and retention tests; production gates in section 13 signed off by responsible reviewers.

### Phase 29 — Deployment and production readiness
**Dependencies:** 27–28. **Astra prompt:** Create reproducible containers and environment-specific infrastructure, migration job, separated background worker, TLS, secrets manager, health/readiness checks, PostgreSQL backups and restore drill. Extend GitHub Actions with pinned dependencies, staged verification and approved deployment workflow. Add metrics for ingestion, reconciliation review backlog, MCP errors and data freshness, with redacted logs. Deploy synthetic sandbox first, not live financial services.

**Acceptance:** clean staging deployment, end-to-end fictional worker journey, backup restore validated, migration rollback/forward recovery rehearsed, documented runbooks, provider feature flags off until approval. No claim of production readiness where a gate remains blocked.

## 11. Baseline and ongoing developer commands

Run from repository root in a clean branch/working tree. The original project uses port 8002 for local API. Check `mobile/src/api/client.ts` before setting the base URL (it may expect `/api/v1`). Use the existing `.env.example` with dummy values; never commit actual `.env` or share credentials. Python 3.12 and Node 22 match existing CI; current pyproject allows Python >=3.11, so document supported versions rather than silently changing them.

```bash
# backend (POSIX)
cd backend
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m compileall -q app
DATABASE_URL=sqlite:///./baseline_migration_check.db alembic upgrade head
alembic heads
python -m pytest -v
uvicorn app.main:app --host 127.0.0.1 --port 8002
```

On Windows PowerShell use `py -3.12 -m venv .venv`, `.\.venv\Scripts\Activate.ps1`, and `$env:DATABASE_URL='sqlite:///./baseline_migration_check.db'` for the migration command. Use a fresh disposable DB, not existing personal data. OpenAPI at `http://127.0.0.1:8002/openapi.json`; docs at `/docs`.

```bash
# separate shell; from repository root
cd mobile
npm ci
npm run typecheck
npx expo export --platform web
npm run web
```

Use existing docker-compose for optional PostgreSQL/Redis; verify ports and config before starting. Avoid destructive volume removal. Record actual version and dependency resolution; add lock strategy as Phase 00 ADR. Native SMS/audio features may require a development build rather than Expo Go.

## 12. Evaluation and acceptance matrix

Targets below are proposed project goals, not observed results. Use separate synthetic development and held-out test datasets. Measure real worker outcomes only in an approved, voluntary adult research pilot using minimized data; no banking credentials or private inboxes.

| Metric | Proposed gate / evaluation |
|---|---|
| Money calculation | All deterministic financial fixtures exact to paise |
| Idempotency | Zero duplicates on defined replay/concurrency test cases |
| Reconciliation | Report pairwise precision/recall and false merges; require manual review for ambiguous cases; prioritize avoiding false merges |
| Extraction | Field-level amount, currency, direction, date, reference accuracy; report by provider and unseen template; proposed >=95% amount/direction exact-match on held-out synthetic data, not production claim |
| Classification | Macro F1 and confusion matrix; explicitly report loans, refunds, transfers, pending/failed cases |
| Forecast | Chronological backtest; compare naive baseline; MAE and interval coverage; disable unreliable model |
| MCP | Exact correspondence to domain outputs for defined queries; unauthorized access rejected; abstention on missing data |
| Trust | Verification labels consistent with source; correction and revocation tested; scam false-positive/negative measures |
| Accessibility | Core task completion in four languages; keyboard and voice alternatives; screen-reader checks |
| Performance | Establish measured baseline with representative synthetic fixtures; agree p95 budgets before tuning; report data size and environment |
| Privacy | Zero secrets/private raw messages in test logs; tenant isolation, deletion and revocation tested |
| Reliability | Retry, webhook replay, worker restart, stale cursor and backup restore fixtures |

### Golden end-to-end demonstration

Use a fictional adult delivery partner with Zomato and Swiggy earnings records. Import a synthetic settlement email, matching bank SMS and shared receipt. Show one ₹850 receipt, not three. Import a second distinct ₹850 credit and preserve it. Add fictional fuel expense, a personal expense and internal transfer. Confirm reviewed candidates. Show daily earned/received/net values and pending settlements with evidence. Display historical platform profitability only where work hours exist. Ask for the same financial summary through MCP voice/chat; verify numeric equality with REST. Simulate a repair expense in Plan without mutating ledger. Preview an income passport, sandbox credit status, insurance coverage/claim draft and emergency savings goal. Revoke a connection and show access stopped. Exercise another fictional worker to prove isolation.

## 13. Release gates and non-goals

| Gate | Required evidence |
|---|---|
| G0 — Local baseline | Phase 00 complete with reproducible status |
| G1 — Ledger integrity | Confirmation, reconciliation, provenance, privacy and financial math tests |
| G2 — Synthetic BFSI | Full fictional journey covering payments, credit, insurance, savings |
| G3 — AI safety | Read-only MCP, scoped auth, injection resistance, exact financial answers, fallback |
| G4 — Connector readiness | Provider-approved scopes, consent, encrypted credentials, deletion, contract tests |
| G5 — Live financial services | Authorized regulated partners, current legal/provider review, approved disclosures and controls |
| G6 — Operations | Staging checks, backups/restore, monitoring, incident response, security review |

G4–G6 are not assumed satisfied by code completion. Feature flags default off for external data and financial actions. Never label ShiftShield a bank, insurer or lender. Do not offer real financial products to minors. No silent surveillance, private account scraping, automated work acceptance, financial transfers or unauthorized access. Do not use actual worker financial data to train models by default. No guaranteed earnings, credit approval, insurance claim or fraud protection.

## 14. GitHub references and official documentation

The following public repository listings were surfaced and checked in the research for this README. They are **references for architecture and comparison**, not instructions to clone wholesale or evidence that their claims have been independently reproduced. Astra must inspect current README, license, maintenance, commit SHA, tests and dependency compatibility before reuse. Do not copy GPL or other incompatible code into this Apache-2.0 project without explicit license review. Keep a source/attribution register in `docs/REFERENCES.md` and avoid importing unnecessary dependencies.

| Reference | Link | Study for |
|---|---|---|
| Official MCP Python SDK | https://github.com/modelcontextprotocol/python-sdk | Server/client, transports, typed tool contracts, version compatibility |
| MCP reference servers | https://github.com/modelcontextprotocol/servers | Tool design and reference implementations; not inherently production safe |
| LangChain documentation repo | https://github.com/langchain-ai/docs | MCP adapter integration into existing orchestration |
| Umber | https://github.com/DeepakSilaych/umber | Local-first Indian SMS parsing and correction-driven categorization |
| Pckt | https://github.com/pritam-ravani/pckt | Existing SMS/email expense tracking; competitor to generic finance inbox |
| Indian Payment SMS Dataset | https://github.com/skyaara/indian-payment-sms-dataset | Synthetic Indian bank/UPI message fixtures; verify dataset labels/license |
| expenseTracker | https://github.com/dhruvrathore/expenseTracker | Parser isolation and tests for Indian bank formats |
| Expense_tracker | https://github.com/allwin-antony/Expense_tracker | On-device classification architecture |
| UPIPulse | https://github.com/Neilboss/UPIPulse | Transaction source linkage and ledger UX; adopt stricter raw-message minimization |
| Splink | https://github.com/moj-analytical-services/splink | Probabilistic record linkage concepts and evaluation; not a drop-in financial reconciliation solution |

Additional earlier-discussed repository leads below are **not independently reverified in this README pass**. Astra should verify availability, project scope, license and actual implementation before using them; discard any broken or misleading links. Do not present these as official Paytm implementations.

- KaamPay (worker-oriented financial inclusion): https://github.com/KaamPay/KaamPay
- Kaam Card (portable income profile): https://github.com/phadtareshivansh/Kaam-card
- RIIDE (gig worker platform): https://github.com/VaradSinghal/RIIDE
- GigForge (benefits infrastructure): https://github.com/Nitanshu715/GigForge-Gig-Worker-Infrastructure
- Gig Worker Earnings (synthetic earnings analysis): https://github.com/Ajaypatel06/Gig-Worker-Earnings
- PaySafe AI (fraud protection prototype lead): https://github.com/pranayyb/paytm-paysafe-ai
- Microsoft MCP learning material: https://github.com/microsoft/mcp-for-beginners
- LangChain MCP adapters: https://github.com/langchain-ai/langchain-mcp-adapters

Official documentation starting points (recheck current versions and policies before implementing):

- MCP SDK docs: https://py.sdk.modelcontextprotocol.io/ ; protocol: https://modelcontextprotocol.io/
- Google Gmail OAuth scopes: https://developers.google.com/workspace/gmail/api/auth/scopes ; change notifications: https://developers.google.com/workspace/gmail/api/guides/push
- Google Play SMS permissions: https://support.google.com/googleplay/android-developer/answer/10208820 ; privacy/data declaration: https://developer.android.com/privacy-and-security/declare-data-use
- WhatsApp Business: https://developers.facebook.com/documentation/business-messaging/whatsapp/overview/
- Account Aggregator ecosystem: https://sahamati.org.in/ ; RBI: https://www.rbi.org.in/
- Paytm developer documentation: https://www.paytmpayments.com/docs
- FastAPI: https://fastapi.tiangolo.com/ ; SQLAlchemy: https://docs.sqlalchemy.org/ ; Alembic: https://alembic.sqlalchemy.org/ ; Expo: https://docs.expo.dev/

## 15. Research and competitor context

These are research leads and hypotheses, not validated novelty or production capabilities. Earlier conversation research included sources that have not all been reopened in this pass. Astra should verify title, authors, date, DOI, methodology, sample, full text where available and relevance before citing any result. Do not claim a statistic or paper proves nationwide conditions without its population and limitations.

| Topic | Source / lead | Implication |
|---|---|---|
| Worker financial lives | https://dvararesearch.com/the-financial-lives-of-platform-workers-a-diaries-study-in-bengaluru-india/ | Investigate irregular earnings and real work costs |
| Financial inclusion | https://www.cgap.org/gig-platforms-and-financial-inclusion | Assess existing fintech approaches |
| Worker grievance mechanisms | https://www.ilo.org/resource/report/building-understanding-access-grievance-handling-and-labour-dispute | Understand payout/claim resolution pain points |
| Earnings volatility research lead | https://arxiv.org/abs/2609.13178 | Verify GigSaathi and earnings tracking study before claiming findings |
| On-device financial SMS extraction | https://journals.mriindia.com/index.php/ijacte/article/view/2996 | Compare NER and deterministic parsing |
| IEEE financial reconciliation lead | https://ieeexplore.ieee.org/abstract/document/11496226 | Verify bibliographic metadata and multi-agent methodology |
| IEEE budget manager lead | https://ieeexplore.ieee.org/abstract/document/11318459 | Verify categorization and forecasting approach |
| IEEE financial AI governance lead | https://ieeexplore.ieee.org/abstract/document/11779685 | Verify scoped tool governance and audit approach |
| IEEE gig worker study lead | https://ieeexplore.ieee.org/abstract/document/11634657 | Verify actual worker population and findings |

Competitor research starting points: KarmaLife (https://karmalife.ai/), Dvara (https://www.dvara.com/), Entitled (https://www.entitled.co.in/), Bounce Daily/Task (https://www.bouncedaily.in/), Shadowfax (https://www.shadowfax.in/), Mystro (https://mystrodriver.com/), Gridwise (https://gridwise.io/), Solo (https://www.worksolo.com/). Check actual geographic/platform coverage, partner requirements, features and limitations. Generic tracking, alternative credit scoring, multi-app discovery and weather insurance are not automatically novel. Validate whether the combined financial evidence and coordination workflow addresses unmet needs.

IEEE Advanced Search: https://ieeexplore.ieee.org/search/advanced. Search `("financial SMS" OR "transaction notification") AND ("information extraction" OR "named entity recognition")`, `"financial reconciliation" AND "record linkage"`, `"Model Context Protocol" AND "security"`, `("gig workers" OR "delivery workers") AND "income volatility"`, `"platform workers" AND "financial inclusion"`, `"multi-homing" AND "gig economy"`, `"privacy preserving" AND "financial data processing"`. Expand to ILO, CGAP, Google Scholar and government research for socioeconomic evidence. Record source verification dates.

## 16. Documentation and handoff structure

Keep this README as the master roadmap. Create detailed docs only as needed, with no speculative files falsely marked implemented:

```text
README.md
AGENTS.md                         # concise agent invariants and commands
 docs/
   BASELINE_README.md
   BASELINE_AUDIT.md
   IMPLEMENTATION_STATUS.md
   REFERENCES.md
   architecture.md
   data-contracts.md
   api-contracts.md
   mcp-contracts.md
   security-and-privacy.md
   evaluation.md
   operations.md
   adr/
   phases/                        # phase plans and results as implemented
```

`AGENTS.md` should summarize section 2, financial invariants, authorization/consent rules, testing commands and the instruction to work on one phase only. Each phase record should state status (`NOT_STARTED`, `IN_PROGRESS`, `VERIFIED`, `BLOCKED`, `SANDBOX_ONLY`), dependencies, implementation scope, migrations, files, test results, known issues and next action. A phase may be verified in synthetic mode without satisfying production release gates.

## 17. Copy-paste first instruction to Astra

> Read this README in full and inspect the existing ShiftShield repository before modifying any code. Begin with **Phase 00 only**. Preserve the existing frontend, backend, financial engine, LangGraph copilot, voice components, migration history, tests, and product identity. Establish the actual current baseline using a reproducible Python 3.12 / Node 22 environment, run the existing CI-equivalent checks, inspect the API contracts and render the existing frontend using synthetic users if possible. Document what is working, mocked, missing, blocked or unverified. Verify the references relevant to Phase 00, create the baseline audit and implementation status, and report exact commands and results. Do not start Phase 01 until the baseline and blockers are clearly recorded. Do not use real banking data or credentials. Do not claim a passing test that was not executed. Once Phase 00 is reviewed, proceed phase by phase using the acceptance criteria and preserve regression coverage.

**End state:** ShiftShield becomes a coherent, auditable financial intelligence application for delivery workers, with a working synthetic environment and independently gated authorized production connectors. The canonical ledger and deterministic financial engine, not the language model, remain the source of financial truth.
