# ShiftShield — Complete Product Knowledge & Hackathon Blueprint

> **Working product name:** ShiftShield  
> **Tagline:** Earn from anywhere. Understand everything. Stay financially prepared.  
> **Product type:** Standalone mobile-first application with a proposed Paytm partner integration  
> **Primary users:** Gig workers earning through one or more platforms or independent jobs  
> **Hackathon context:** Paytm BFSI challenge — trust, conversational financial services, and underserved segments  
> **Document status:** Product concept and implementation blueprint. This is not a statement that the application, APIs, partnerships, or integrations have already been built or approved.

---

## 1. Executive summary

ShiftShield is a multilingual, AI-assisted financial companion for gig workers with irregular or multi-source income. It brings income and expense records into one place, calculates actual take-home earnings, helps workers understand upcoming financial commitments, identifies unusual changes in income, and lets users test financial what-if scenarios.

The product is designed as a **standalone application**. Paytm integration is a planned partnership/integration layer, not a claim that ShiftShield can directly read a user's Paytm wallet, UPI history, bank account, or other platform records.

The core product idea is **financial resilience rather than another loan marketplace**:

- Help workers understand what they actually earn after work-related costs.
- Help them see how their cash position may change when earnings fluctuate.
- Warn them when a meaningful income change could affect known upcoming obligations.
- Let them test scenarios before making spending decisions.
- Make the information accessible through text and regional-language voice interaction.
- Explain calculations and recommendations instead of presenting unexplained AI answers.

### The three main differentiators

1. **Universal Gig Income View:** combine a worker's income records from multiple platforms and independent jobs into one understandable view.
2. **Income Shock Radar:** detect unusual earnings drops relative to the worker's own baseline and assess their possible effect on known expenses.
3. **What-if Financial Simulator:** let a worker test changes in income or expenses and see the calculated impact on their budget and reserve.

The voice assistant and fraud-message analysis support the core experience. They should not distract from proving that the financial calculations and alerts work correctly.

---

## 2. Challenge alignment

The Paytm challenge framing discussed by the team contains three opportunity areas. ShiftShield is intended to connect all three.

| Challenge theme | ShiftShield response |
|---|---|
| Trust as a product feature | Explainable calculations, clear assumptions, transparent alerts, user-controlled data, and a supporting ScamShield workflow. |
| Conversations, not screens | Text and voice-based access to financial information in supported Indian languages. |
| Underserved segments | A financial-planning and resilience tool designed around irregular income across gig work. |

The product should not claim that it has solved financial inclusion generally. It should demonstrate a specific, testable improvement in how a gig worker understands irregular earnings and prepares for upcoming commitments.

---

## 3. Problem statement

Gig workers may receive earnings from multiple platforms, employers, clients, and independent jobs. Their income can vary by day or week. Work-related costs such as fuel, vehicle maintenance, mobile data, equipment, materials, platform fees, and other operating expenses can make gross payout a poor representation of actual take-home income.

A worker may need to check different applications, messages, bank statements, and personal notes to understand their overall financial position. Even when financial products such as credit or insurance are available, the worker may still struggle to answer practical questions:

- How much did I earn across all my work this week or month?
- How much did I spend to earn that money?
- What is my approximate take-home income?
- How much money do I need for rent, EMI, fuel, bills, and family commitments?
- What happens if I earn less next week?
- Can I afford an unexpected repair?
- How much can I safely spend after accounting for the information I have entered?
- Is a message or payment request suspicious?

### Product problem statement

> Gig workers have access to multiple earning platforms and financial products, but often lack a unified, understandable way to track irregular income, account for work-related costs, anticipate potential cash-flow stress, and make informed financial decisions.

### Important distinction

ShiftShield is not designed to guarantee income, predict the future with certainty, provide credit, sell insurance, or make financial decisions on behalf of users. It provides record-keeping, calculations, scenario analysis, educational explanations, and alerts based on available data.

---

## 4. Target users and initial market

### Strategic target

The long-term target is **all gig workers across multiple platforms and independent work arrangements**.

### Initial worker categories

| Worker group | Examples | Common income sources | Typical work-related costs |
|---|---|---|---|
| Delivery partners | Food, grocery, and quick-commerce delivery | Order payouts, incentives, tips | Fuel, vehicle maintenance, mobile data, repairs |
| Cab and auto drivers | Ride-hailing and independent rides | Ride payments, incentives, tips | Fuel, vehicle EMI, insurance, maintenance |
| Freelancers | Developers, designers, writers, consultants | Project fees, retainers, milestone payments | Software, equipment, connectivity, professional services |
| Home-service and task workers | Electricians, plumbers, cleaners, repair workers | Per-job or daily payments | Travel, tools, materials, equipment |
| Other independent workers | Tutors, creators, event workers, temporary workers | Client payments, commissions, task fees | Varies by occupation |

### Product strategy

- Build a **universal worker financial profile**, not separate apps for every occupation.
- Let users select one or more work categories and add multiple income sources.
- Use configurable expense categories based on the worker's job.
- For the hackathon prototype, demonstrate three representative profiles: a delivery partner, a driver, and a freelancer.
- Do not claim live integrations with all gig platforms unless authorised APIs or partnerships actually exist.

### Example persona: Ravi

Ravi earns from a food-delivery platform and a ride-hailing platform. His earnings vary each week. He pays for fuel, vehicle maintenance, rent, mobile data, and an EMI. He wants to understand his actual income and avoid being surprised by a cash shortage.

Ravi should be able to:

1. Add or import his income records.
2. Record work and household expenses.
3. See gross income and estimated net income.
4. See upcoming commitments he has entered.
5. Receive an alert when recent income differs materially from his usual pattern.
6. Ask what-if questions in a familiar language.
7. Understand exactly how the app arrived at a result.

---

## 5. Product positioning

### One-line pitch

> ShiftShield is a multilingual AI financial companion that brings together gig workers' income across multiple sources, helps them understand take-home earnings, identifies potential financial stress, and supports safer financial decisions through explainable calculations and conversational AI, with a proposed Paytm partner-payout integration.

### Short pitch

Existing services can help workers access financial products such as credit, insurance, or savings. ShiftShield focuses on the day-to-day financial picture: what a worker earns, what it costs to earn it, what commitments are coming up, and how changes in income could affect their financial position.

### Positioning statement

**From earning money to understanding and protecting financial stability.**

### What ShiftShield is

- A multi-source income and expense record.
- A net-earnings and cash-flow calculation tool.
- A personal income-pattern monitor.
- A what-if financial simulator.
- A multilingual financial-information assistant.
- A supporting suspicious-message analysis tool.

### What ShiftShield is not

- Not a lending company.
- Not an insurance underwriter or insurer.
- Not a bank or wallet.
- Not a replacement for Paytm, UPI, or gig-platform apps.
- Not a guaranteed income or credit-score prediction service.
- Not an unauthorised scraper of platform or bank data.
- Not an autonomous agent that can transfer, withdraw, borrow, or invest money without proper authorisation and user approval.

---

## 6. Competitive landscape and differentiation

The following companies/products were identified during the team's initial desk research. Their public feature descriptions should be checked again before a final submission or pitch. A feature not mentioned in a public description is **not proof** that a competitor does not offer it.

### 6.1 Competitor profiles

#### KarmaLife / OnionLife

- Focus: financial services and financial wellness for gig and blue-collar workers.
- Publicly described areas include earned wage access, credit/loans, and other financial wellness services.
- Why it matters: it is a direct competitor for gig-worker financial services and liquidity.
- ShiftShield distinction: focus on consolidating income and work costs, explaining cash flow, and helping a worker examine possible financial stress before considering borrowing.
- Website identified in research: https://www.onionlife.in/

#### Liwip

- Focus: gig-worker infrastructure and a portable worker/financial identity.
- Publicly described areas include worker services and a financial identity/ledger concept connected to access to financial services.
- Why it matters: it addresses the gap between informal work histories and formal financial access.
- ShiftShield distinction: focus on a day-to-day income intelligence and scenario-planning experience rather than primarily on worker identity or an ecosystem of worker services.
- Website identified in research: https://www.liwip.com/

#### Ooru

- Focus: financial identity and financial inclusion for informal workers, including domestic workers.
- Publicly described areas include audio-first onboarding, work/attendance and income records, and connections to financial services.
- Why it matters: it demonstrates that audio-first and local-language financial inclusion are already being explored.
- ShiftShield distinction: target multiple gig-work categories and centre the experience on multi-source cash-flow intelligence, work-related expenses, income-shock alerts, and what-if simulation.
- Website identified in research: https://ooru.finance/

#### GigCash / BillMart

- Focus: credit for gig workers, including short-term or earnings-linked credit.
- Why it matters: it addresses liquidity and emergency borrowing.
- ShiftShield distinction: help the worker understand earnings, costs, obligations, and scenarios. Do not position ShiftShield as a competing lender.
- Launch material identified in research: https://www.billmart.com/press/pr-bm-gigcash.pdf

#### Hello Ujjivan

- Focus: voice-guided and regional-language banking.
- Why it matters: it shows that conversational/voice banking is not, by itself, a unique proposition.
- ShiftShield distinction: voice is an accessibility layer for gig-worker-specific income intelligence, not the entire product.
- Official page identified in research: https://www.ujjivansfb.bank.in/hello-ujjivan-mobile-banking

#### Finviro (adjacent product to investigate)

- Identified during research as a freelancer/irregular-income finance product with features described around multiple income sources, irregular-income budgeting, cash-flow views, voice expense entry, savings buffers, and safe-to-spend calculations.
- Why it matters: it overlaps with several features initially considered for ShiftShield.
- ShiftShield distinction to validate: deeper occupation-specific gig income and work-cost modelling, cross-platform earnings records, income-shock explanations tied to upcoming commitments, and worker-oriented multilingual support.
- Research listing previously identified: https://apps.apple.com/in/app/finviro-freelancer-finance/id6757522252
- Validation note: check listing availability, developer identity, actual live features, and target geography before treating this as a current direct competitor.

#### Paytm (platform context and potential partner)

- Paytm already provides digital payments and has publicly described payment security, support, and merchant/payment services.
- Why it matters: ShiftShield should complement Paytm's ecosystem rather than claim to replace core Paytm payment or fraud-protection functionality.
- Proposed relationship: standalone ShiftShield application with a possible authorised Paytm payout/payment integration, subject to access, credentials, approval, and a valid merchant/partner use case.
- Public fraud-awareness page previously identified: https://paytm.com/blog/payments/upi/upi-frauds/

### 6.2 High-level comparison

This is a directional comparison based on the public descriptions discussed by the team, not an independently verified product audit.

| Capability | KarmaLife | Liwip | Ooru | GigCash | Hello Ujjivan | Finviro | ShiftShield proposal |
|---|---|---|---|---|---|---|---|
| Gig/worker focus | Strong | Strong | Informal-worker focus | Gig-worker credit | General banking | Freelancer/irregular income | All gig-worker categories |
| Work/income records | Related | Financial identity | Work/income records | Earnings-linked use | Banking records | Income records | Unified multi-source ledger |
| Credit access | Publicly described | Publicly described | Publicly described/partner-linked | Core focus | Banking product dependent | Not core focus | Not offered; explain options only |
| Insurance | Publicly described in ecosystem | Publicly described | Publicly described/partner-linked | Not core focus | Banking/partner dependent | Not core focus | Future discovery only |
| Voice/local language | Not the primary differentiation in reviewed descriptions | Not primary reviewed focus | Audio-first | Not primary reviewed focus | Voice banking | Voice input described | Voice as access to financial intelligence |
| Irregular-income budgeting | Related financial wellness | Not established in reviewed description | Not established in reviewed description | Credit/earnings context | Not core focus | Publicly described | Core focus |
| Income shock alert | Not established in reviewed description | Not established in reviewed description | Not established in reviewed description | Not core focus | Not core focus | Validate actual scope | Core proposed feature |
| What-if simulator | Not established in reviewed description | Not established in reviewed description | Not established in reviewed description | Not core focus | Not core focus | Validate actual scope | Core proposed feature |
| Work-cost-adjusted net earnings | Validate | Validate | Validate | Validate | Not core focus | Validate | Core proposed feature |
| Explainable financial recommendations | Validate | Validate | Validate | Validate | Not core focus | Validate | Core design principle |

**Never say:** "No competitor has this feature" unless a thorough and current product review supports that statement.

**Safer pitch language:** "ShiftShield differentiates itself by combining multi-source gig income records, work-cost-aware net earnings, income-shock monitoring, and explainable scenario planning in one worker-focused experience."

### 6.3 Competitive strategy

- Do not compete with KarmaLife on loan distribution.
- Do not compete with Liwip on portable identity infrastructure.
- Do not compete with Ooru simply by adding voice or local-language onboarding.
- Do not compete with Hello Ujjivan by creating another voice-banking application.
- Do not claim safe-to-spend or cash-flow planning is entirely new; adjacent products already exist.
- Compete through the **combination**, gig-work context, multi-source records, work-related expense modelling, early warnings, and transparent what-if analysis.

---

## 7. Unique innovation in detail

### 7.1 Universal Gig Income Graph

**Purpose:** Build one financial view from multiple income sources.

Inputs may include:

- Manual income entries.
- CSV uploads.
- User-provided payout statements.
- User-approved records from a future authorised partner connection.
- Independent client/job payments.

Each earning record should capture, where available:

- Source/platform name.
- Work category.
- Gross payout.
- Incentives/bonus.
- Tips.
- Deductions/fees.
- Date and payout period.
- Currency.
- Reference/transaction identifier, if supplied.
- Verification or import status.
- Data source/provenance.

The application should show the source and status of the data. It must not label manually entered figures as platform-verified.

### 7.2 Work-cost-aware net earnings

A worker needs to see the cost of earning the income, not only gross payout.

A basic calculation is:

`Net work earnings = Gross earnings + incentives + tips - platform deductions - work-related expenses`

Examples of work-related expenses:

- Fuel and charging.
- Vehicle maintenance and repairs.
- Vehicle rental/EMI where the user elects to include it as a work/financial commitment.
- Mobile data.
- Equipment and tools.
- Materials.
- Software and other professional operating costs.

The app must distinguish:

- Work-related operating costs.
- Household/personal expenses.
- Financial obligations such as EMI or rent.
- Savings goals/reserves.

Avoid double-counting an expense if it is already included in an imported net payout or deduction.

### 7.3 Income Shock Radar

**Purpose:** Detect meaningful changes in earnings and assess potential effects on known commitments.

Initial implementation can use transparent statistical rules rather than a complex machine-learning model.

Possible first version:

1. Calculate a baseline from a sufficiently long period of usable earnings history.
2. Calculate a recent rolling average or median over a chosen period.
3. Compare recent earnings with the baseline.
4. Check minimum data requirements before producing an alert.
5. Apply a configurable percentage/absolute drop threshold.
6. Check whether upcoming obligations could be affected.
7. Produce an explanation with the comparison window, data points, and assumptions.

Example alert:

> Your recent average daily earnings are 35% below your previous baseline. Based on the rent and EMI dates you entered, your available funds may be insufficient. Review the upcoming commitments and test a lower-income scenario.

The threshold in this example is illustrative, not a universal financial rule.

The model should:

- Avoid alerts when there is insufficient data.
- Account for known weekly patterns where possible.
- Distinguish a temporary low-earning day from a persistent decline.
- Show the baseline and comparison period.
- Explain confidence/uncertainty.
- Never state that a future shortfall is certain.

### 7.4 What-if Financial Simulator

**Purpose:** Let users test hypothetical changes using a deterministic calculation engine.

Supported scenarios:

- Income decreases by a chosen percentage or fixed amount.
- A worker takes days off.
- A vehicle/equipment repair occurs.
- A client/platform payout is delayed.
- Household expenses increase.
- A new recurring expense is added.
- A savings reserve target changes.

A basic formula:

`Projected discretionary amount = Available cash + expected income - known expenses - chosen reserve`

If the result is negative, show the estimated shortfall. If it is positive, show the estimated discretionary amount.

The application must state whether each input is actual, user-entered, imported, or estimated.

### 7.5 Safe-to-spend calculation

Safe-to-spend is an estimate, not a guarantee or personalised investment recommendation.

For the MVP:

`Safe-to-spend = Available funds + expected income within the selected period - known essential expenses - chosen safety reserve`

Rules:

- Do not include uncertain earnings as guaranteed money.
- Let users inspect and edit obligations.
- Show the forecast period.
- Show included and excluded items.
- Display a warning when required input data is missing.
- Do not imply that an available amount is safe if bills, debts, or cash needs are unknown.

### 7.6 Multilingual Financial Copilot

The copilot should answer questions using the worker's actual ShiftShield records and tools.

Example questions:

- "How much did I earn this week?"
- "How much did fuel cost me this month?"
- "Can I afford my rent based on the information I entered?"
- "What if I earn 30% less next week?"
- "How much can I keep aside as an emergency reserve?"
- "Explain this EMI term in Kannada."

The LLM should identify intent and call tools. It must not invent financial figures or perform arithmetic by free-form text generation.

### 7.7 ScamShield (supporting module)

The user may paste text or upload a screenshot of a suspicious message/payment request.

The feature should:

1. Extract the visible message text (OCR may be needed for images).
2. Identify common suspicious indicators such as urgency, impersonation, requests for PIN/OTP, remote access, payment to unlock an account, or suspicious links.
3. Explain which indicators triggered concern.
4. Avoid declaring a message definitively safe based only on text.
5. Tell the user not to share PINs, passwords, or OTPs.
6. Direct the user to official channels for verification/reporting.

For the hackathon MVP, a paste-text workflow is sufficient. Screenshot OCR can be added if reliable within the build time.

---

## 8. Feature priority and scope control

### P0 — Must work in the hackathon MVP

1. Worker onboarding and profile.
2. Multiple income sources.
3. Manual income entry and CSV import.
4. Expense tracking with job-specific categories.
5. Gross-to-net earnings calculation.
6. Upcoming obligations and reserve settings.
7. Income Shock Radar using transparent rules.
8. What-if simulator.
9. Safe-to-spend estimate with clear calculation breakdown.
10. AI copilot that calls deterministic financial tools.
11. At least one regional-language voice demo, if speech API access is available.
12. Synthetic demo profiles and test datasets.

### P1 — Include only after P0 is reliable

- ScamShield paste-text analysis.
- Screenshot message analysis.
- More regional languages.
- More detailed charts and exportable summaries.
- Paytm sandbox or partner-payout workflow demonstration, if valid access is provided.
- Notifications and alert preferences.

### Future roadmap (not required for the hackathon)

- Authorised platform payout partnerships.
- Consent-based bank-data integration through eligible Account Aggregator/FIU arrangements.
- Verified portable income history.
- Insurance product discovery through regulated partners.
- Credit product discovery through authorised lenders.
- Partner APIs for worker reimbursements/incentives.
- More advanced forecasting after collecting sufficient consented data and validating model performance.

### Explicit non-goals for the hackathon

- Building a lender or issuing loans.
- Underwriting insurance.
- Autonomous money transfer or withdrawal.
- Scraping private data from Swiggy, Zomato, Uber, Ola, Rapido, Blinkit, Zepto, Paytm, or bank apps.
- Claiming live Paytm access without approved credentials and partner permission.
- Claiming guaranteed prediction accuracy.
- Building separate full products for every gig-worker category.
- Building a full financial identity/credit scoring network.

---

## 9. Product workflows

### 9.1 Onboarding

1. User creates an account using a supported authentication method.
2. User chooses preferred language.
3. User selects one or more worker categories.
4. User adds income sources/platform names.
5. User enters recurring commitments, such as rent and EMI, if they want to track them.
6. User sets an optional emergency reserve target.
7. App explains what information it collects and why.
8. User can skip optional details and add them later.

### 9.2 Add income

1. User selects a source.
2. User enters amount/date/type or uploads a supported CSV.
3. App parses and previews the record.
4. User reviews and confirms.
5. Record is saved with its source/provenance and verification status.
6. Dashboard recalculates totals.

### 9.3 Add expense

1. User selects an expense category or speaks/types the expense.
2. The system extracts amount, date, and category.
3. User confirms ambiguous entries.
4. Expense is saved.
5. Work-related and household expenses remain separately visible.

### 9.4 Income shock alert

1. Scheduled calculation or user request triggers analysis.
2. System checks whether enough history exists.
3. Financial engine compares recent earnings to baseline.
4. Engine checks upcoming obligations.
5. If a threshold is crossed, it creates an alert with evidence.
6. Copilot explains the alert in simple language.
7. User can open the simulator from the alert.

### 9.5 What-if simulation

1. User asks a question, e.g. "What if my income falls by 35% next week?"
2. Intent agent extracts the scenario variables.
3. User confirms ambiguous period/amounts.
4. Scenario engine calculates results.
5. Copilot explains the outcome and assumptions.
6. No actual payment, savings transfer, or other transaction is executed.

### 9.6 Paytm partner payout workflow (future/authorised only)

1. A participating platform/employer provides a verified incentive/reimbursement event.
2. ShiftShield displays its source and approval status.
3. Worker requests payout where supported.
4. Partner's authorised backend validates entitlement and approval.
5. Partner initiates payout using an approved Paytm merchant/partner integration.
6. ShiftShield shows the transaction status returned by the partner.

For the hackathon, use a clearly labelled sandbox or simulated partner response unless real credentials and approval are provided. Do not simulate a transaction and describe it as a live Paytm payout.

---

## 10. Multi-agent architecture

### 10.1 Design principle

Use a **LangGraph supervisor/workflow architecture**. Agents have defined responsibilities, and deterministic services perform financial calculations. The system should not create agents merely to increase their number.

### 10.2 Agents and components

| Component | Responsibility | Example tools/actions |
|---|---|---|
| Supervisor Agent | Classify user intent and coordinate workflows | `get_income_summary`, `run_cashflow_analysis`, `run_scenario`, `analyse_message` |
| Voice & Intent Processor | Convert speech to text, detect language, extract intent and entities | STT, language detection, amount/date extraction |
| Income Intelligence Agent | Categorise income and expenses, reconcile duplicates, combine sources | `add_income`, `import_csv`, `get_income_by_source`, `categorise_expense` |
| Financial Health Engine | Calculate gross/net earnings, commitments, reserve and cash-flow estimates | Deterministic Python services |
| Income Shock Analyzer | Compare recent earnings with personal baseline and assess potential stress | Baseline calculation, threshold rules, alert creation |
| Scenario Agent | Parse a hypothetical and call the calculation engine | `simulate_income_drop`, `simulate_new_expense`, `simulate_days_off` |
| ScamShield Analyzer | Identify suspicious message patterns and explain warning signs | Rules, text classification, optional OCR |
| Response Agent | Produce a concise, grounded explanation in the user's language | LLM response generation, TTS |
| Consent/Safety Layer | Enforce permissions, data access rules, and action approval | Consent checks, audit logs, transaction guard |

### 10.3 Workflow diagram

```mermaid
flowchart TD
    U[Worker: voice, text, or file] --> V[Voice and Intent Processing]
    V --> S[LangGraph Supervisor]
    S --> I[Income Intelligence]
    S --> F[Financial Health Engine]
    S --> H[Income Shock Analyzer]
    S --> W[Scenario Agent]
    S --> C[ScamShield Analyzer]
    I --> DB[(PostgreSQL Ledger)]
    DB --> F
    F --> H
    F --> W
    C --> G[Consent and Safety Checks]
    H --> G
    W --> G
    F --> G
    G --> R[Response Agent]
    R --> T[Text or Regional Voice Response]
```

### 10.4 Agent implementation requirements

- Use typed input/output schemas (e.g. Pydantic models).
- Use a shared, minimal state object in LangGraph.
- Persist conversation/session state only where needed.
- Keep financial records in PostgreSQL, not in LLM memory.
- Use tool calls with explicit arguments and validation.
- Restrict agents to read-only tools unless a narrowly defined write action is required.
- Require user confirmation before saving ambiguous entries or initiating any consequential action.
- Keep an audit trail for record imports, edits, and partner actions.
- Use deterministic services for all arithmetic.
- Ground every answer in returned tool results.
- Make the assistant say when data is missing or uncertain.

### 10.5 Example agent interaction

User: "I earned ₹900 from delivery today, spent ₹180 on petrol, and ₹70 on food. How much did I make?"

1. Voice/Intent Processor extracts income = ₹900, expenses = ₹180 and ₹70, date = today, source = delivery.
2. Income Agent asks for confirmation if the source/date/category is ambiguous.
3. After confirmation, ledger saves the records.
4. Financial Health Engine calculates the relevant totals.
5. Response Agent explains: "You recorded ₹900 in delivery income and ₹250 in expenses, leaving ₹650 after these recorded costs."
6. The system does not call the ₹650 full take-home income if other expenses/deductions may be missing; it says "after the expenses you recorded."

---

## 11. Technical architecture

### 11.1 Recommended stack

| Layer | Preferred technology | Notes |
|---|---|---|
| Mobile app | React Native + TypeScript | Android-first mobile experience; can support iOS later |
| Optional web admin/demo | React + TypeScript | Useful for hackathon evaluator/demo console |
| Backend API | Python + FastAPI | Typed APIs and business logic |
| Agent orchestration | LangGraph | Supervisor and tool workflows |
| LLM | Gemini or OpenAI | Intent understanding and explanations; provider should be configurable |
| Speech-to-text | Sarvam AI or another supported provider | Depends on API access and language quality |
| Text-to-speech | Sarvam TTS or another supported provider | Regional-language output |
| Database | PostgreSQL | Users, records, obligations, alerts, consent |
| Cache/session | Redis | Short-lived state, job coordination, rate limits if needed |
| Calculations | Python services | Deterministic financial arithmetic and initial statistical methods |
| Charts | React Native chart library / Recharts for web | Income and expense visualisations |
| File handling | Secure upload service/local object store | CSV and statement uploads; validate files |
| Payments | Paytm authorised APIs where approved | Use sandbox/mock adapter until access is confirmed |

Keep technology choices replaceable. Do not add Celery, Kubernetes, vector databases, or complex infrastructure unless the implemented scope needs them.

### 11.2 High-level architecture

```mermaid
flowchart TB
    APP[React Native App] --> API[FastAPI Backend]
    API --> AUTH[Authentication and Consent]
    API --> GRAPH[LangGraph Supervisor]
    API --> DB[(PostgreSQL)]
    API --> CACHE[(Redis)]
    GRAPH --> TOOLS[Typed Financial Tools]
    TOOLS --> CALC[Financial Calculation Services]
    TOOLS --> FRAUD[Scam Analysis Service]
    GRAPH --> LLM[LLM Provider]
    APP --> STT[Speech-to-Text Provider]
    API --> TTS[Text-to-Speech Provider]
    API --> PAY[Paytm Partner Adapter]
    PAY --> MOCK[Sandbox or Mock Integration]
```

### 11.3 Backend modules

Suggested FastAPI modules:

- `auth`: user identity and sessions.
- `workers`: worker profile and category.
- `sources`: income source/platform configuration.
- `earnings`: income CRUD, imports, reconciliation.
- `expenses`: expense CRUD and categories.
- `obligations`: recurring/one-time commitments.
- `financial_engine`: net earnings, cash flow, safe-to-spend.
- `income_shock`: baseline, anomaly/threshold logic, alerts.
- `scenarios`: what-if simulations.
- `copilot`: LangGraph workflow and tool routing.
- `voice`: speech provider integration.
- `scamshield`: suspicious-message checks.
- `consent`: data permissions and revocation.
- `integrations/paytm`: authorised payout/payment adapter.
- `audit`: import/edit/action logs.

---

## 12. Data model

This is a starting schema, not a complete production migration. Use UUID primary keys, timestamps, foreign keys, indexes, numeric decimal values for money, and explicit currency codes.

### workers

- `id`
- `name` (optional display name)
- `phone` or external auth identifier (store securely; avoid unnecessary exposure)
- `preferred_language`
- `created_at`
- `updated_at`

### worker_categories

- `id`
- `worker_id`
- `category` (delivery, driver, freelancer, home_service, other)
- `description` (optional)

### income_sources

- `id`
- `worker_id`
- `source_name` (platform/employer/client/manual)
- `work_category`
- `connection_type` (manual, csv_import, authorised_api, partner_feed)
- `connection_status`
- `created_at`

### earnings

- `id`
- `worker_id`
- `source_id`
- `gross_amount`
- `incentive_amount`
- `tip_amount`
- `deduction_amount`
- `currency`
- `earned_at`
- `payout_at` (nullable)
- `reference_id` (nullable)
- `verification_status` (manual, imported, partner_verified, pending_review)
- `data_provenance`
- `created_at`

### expenses

- `id`
- `worker_id`
- `category`
- `amount`
- `currency`
- `expense_type` (work_related, household, financial_obligation, other)
- `spent_at`
- `source` (manual, imported, voice_entry)
- `description` (optional)
- `created_at`

### obligations

- `id`
- `worker_id`
- `category` (rent, emi, utility, bill, family_commitment, other)
- `amount`
- `currency`
- `due_date`
- `frequency` (one_time, weekly, monthly, other)
- `priority` or `is_essential`
- `status`

### savings_goals / reserves

- `id`
- `worker_id`
- `goal_name`
- `target_amount`
- `current_amount` (only if user provides/reconciles it)
- `currency`
- `target_date` (nullable)

### financial_alerts

- `id`
- `worker_id`
- `alert_type`
- `severity`
- `baseline_period`
- `comparison_period`
- `baseline_value`
- `recent_value`
- `percentage_change`
- `evidence_json`
- `explanation`
- `created_at`
- `status`

### scenario_runs

- `id`
- `worker_id`
- `scenario_type`
- `input_json`
- `result_json`
- `assumptions_json`
- `created_at`

### consent_records

- `id`
- `worker_id`
- `data_source`
- `purpose`
- `data_categories`
- `consent_status`
- `granted_at`
- `revoked_at` (nullable)

### audit_events

- `id`
- `worker_id`
- `actor_type`
- `event_type`
- `resource_type`
- `resource_id`
- `event_metadata`
- `created_at`

### Important data rules

- Use `NUMERIC/DECIMAL`, never floating-point, for stored money values.
- Include currency in every financial record.
- Store event date and payout date separately when available.
- Track provenance and verification status.
- Prevent duplicate CSV imports using stable identifiers or hashes where possible.
- Do not treat estimates as actual transactions.
- Keep consent and audit records.
- Use soft deletion or retention policies where required, and provide appropriate account/data deletion workflows.

---

## 13. Financial calculation rules

All calculations must be deterministic, unit-tested, and independently reproducible.

### 13.1 Gross recorded income

`Gross recorded income = sum(gross earnings + incentives + tips)`

If platform deductions are supplied separately, show them separately. Avoid double-counting when a source amount is already net of deductions.

### 13.2 Net work earnings

`Net work earnings = gross recorded income - platform deductions - recorded work-related expenses`

This is only net of the expenses and deductions known to the app. Label it clearly as **net of recorded work costs**, not guaranteed total take-home income.

### 13.3 Cash-flow estimate

`Estimated closing funds = opening available funds + expected inflows - expected outflows`

Expected inflows must carry a confidence/provenance label. Do not treat speculative income as guaranteed.

### 13.4 Safe-to-spend

`Estimated safe-to-spend = available funds + expected income - known essential expenses - chosen reserve`

The app must show the period and every included input. This is a simple budgeting estimate, not a guarantee that the money is safe to spend.

### 13.5 Income shock percentage

`Income change % = ((recent average - baseline average) / baseline average) * 100`

If the baseline is zero or the sample is inadequate, do not calculate a percentage alert. Use explicit data sufficiency checks.

### 13.6 Scenario calculation

For an income decrease of `d` percent:

`Scenario income = baseline expected income * (1 - d / 100)`

Then recalculate the projected cash-flow and safe-to-spend values using the scenario inputs.

### 13.7 Calculation safeguards

- Validate non-negative amounts where appropriate.
- Check currency consistency.
- Clarify periods (daily, weekly, monthly).
- Prevent duplicate expense inclusion.
- Clearly label actual vs expected vs hypothetical values.
- Use rounding only for display; retain precision internally.
- Unit-test normal, boundary, missing-data, and negative-cash-flow cases.

---

## 14. Paytm integration strategy

### 14.1 Chosen architecture

The team selected:

**Standalone application integrated with Paytm.**

ShiftShield has its own frontend, backend, authentication, database, and product identity. Paytm is a potential payments/payout partner, not the host application and not the source of all worker data by default.

### 14.2 Potential integration: Paytm payouts

A possible use case is an authorised platform/employer paying a verified incentive or reimbursement to a worker through a Paytm business/merchant payout arrangement.

Potential workflow:

1. Employer/platform sends an approved earning/incentive event to its own backend.
2. Partner backend validates the worker and entitlement.
3. Worker sees the approved payout information in ShiftShield.
4. Worker requests or confirms the payout, if the partner flow allows it.
5. Authorised partner backend initiates payout using approved Paytm credentials and funding arrangements.
6. ShiftShield displays the returned status.

This requires real partner approval, authorised API access, valid funding and beneficiary arrangements, and applicable compliance. It must not be represented as available just because public Paytm payment documentation exists.

### 14.3 Payment Gateway

A Payment Gateway is appropriate for merchant checkout use cases. It is **not** an API to read personal Paytm wallet balances or all of a user's Paytm/UPI history.

Do not add payment checkout merely to claim a Paytm integration. Use it only if the product has a legitimate merchant payment flow.

### 14.4 Bank data and Account Aggregator

In a future version, ShiftShield could work with an eligible regulated financial-information user and an authorised Account Aggregator ecosystem to access bank information with explicit consent.

Important limitations:

- An Account Aggregator route is for consent-based financial information sharing, not arbitrary platform scraping.
- Bank transaction data may show money received but may not explain the underlying gig-platform order, incentive, or work expense.
- It does not automatically grant access to private Paytm wallet or platform data.
- It does not permit ShiftShield to initiate transactions through the Account Aggregator.

### 14.5 Hackathon integration fallback

If no approved Paytm credentials or live partner API are available:

- Build an interface/adapter with a mock implementation.
- Clearly label it "Demo simulation" or "Sandbox".
- Use a sample partner-approved incentive event.
- Show request, approval, initiated, success, and failure states.
- Do not claim a live payment was made.

### 14.6 Integration adapter design

Define an interface such as:

```python
class PayoutProvider:
    async def create_payout(self, request): ...
    async def get_payout_status(self, provider_reference): ...
```

Implement:

- `MockPayoutProvider` for local/demo use.
- `PaytmPayoutProvider` only when authorised documentation, credentials, environment, and partner permission are available.

Never expose merchant keys or API secrets in the mobile app or source repository.

---

## 15. Privacy, security, and responsible AI

ShiftShield processes sensitive financial information. Trust must be a product requirement, not a marketing slogan.

### Data protection

- Collect only information required for a clear feature purpose.
- Explain why each category of data is requested.
- Use explicit consent for imports and connected sources.
- Allow users to disconnect sources and revoke consent.
- Encrypt sensitive data in transit and at rest.
- Restrict access by user and role.
- Store secrets in server-side secret management, not source code.
- Avoid retaining raw documents/audio longer than needed.
- Provide audit logs for imports, edits, and partner actions.
- Use secure file validation and size/type limits.
- Apply rate limits and abuse protection to sensitive endpoints.

### Financial safety

- Never request or store UPI PINs, OTPs, bank passwords, or payment app login credentials.
- Do not initiate transfers or withdrawals from an LLM tool.
- Any future payout must be executed by an authorised partner integration with required user/partner approval.
- Make transaction states explicit: draft, awaiting approval, initiated, success, failed, reversed, or unknown.
- Do not claim a payment succeeded until the provider confirms it.

### AI reliability

- All numerical calculations must come from deterministic tools.
- The LLM may interpret requests and explain tool outputs; it must not invent totals.
- Include assumptions and data provenance in responses.
- Ask for clarification when date, amount, source, or period is ambiguous.
- Display uncertainty when the data is incomplete.
- The system must not guarantee future income or financial outcomes.
- Financial guidance should be educational and budgeting-oriented; do not present it as regulated investment, credit, or insurance advice.
- Fraud classification should explain indicators and uncertainty, not guarantee a message is safe.

### Legal/compliance review

Before production launch, obtain appropriate legal/compliance review for data protection, payment services, regulated lending/insurance distribution, advertising, grievance handling, and partner agreements. A hackathon prototype should use synthetic data and sandbox/mock transactions.

---

## 16. Application screens and user experience

### Primary navigation

Suggested bottom navigation:

1. **Home** — financial overview and alerts.
2. **Income** — sources, earnings, imports, net work earnings.
3. **Plan** — obligations, reserves, safe-to-spend, scenarios.
4. **Ask AI** — text/voice financial copilot.
5. **Profile** — occupation, language, permissions, settings.

ScamShield can be accessible from the AI screen and alert area.

### Screen 1: Onboarding

- Welcome and plain-language value proposition.
- Language selection.
- Worker category selection (multi-select).
- Add source/platform name.
- Optional commitments and reserve details.
- Privacy and consent explanation.

### Screen 2: Home dashboard

Show:

- Recorded income for the selected period.
- Recorded work-related expenses.
- Net earnings after recorded work costs.
- Upcoming commitments.
- Estimated safe-to-spend, with assumptions.
- Income Shock Radar alert, if enough data exists.
- Quick actions: Add income, Add expense, Ask ShiftShield.

### Screen 3: Income sources

- List multiple platforms/employers/clients.
- Source totals and date ranges.
- Manual entry and CSV import.
- Imported vs manually entered vs verified labels.

### Screen 4: Financial health

- Gross income and deductions.
- Work expenses.
- Net work earnings.
- Personal/household commitments.
- Cash-flow estimate.
- Historical trends.

### Screen 5: Income Shock Radar

- Baseline and recent income comparison.
- Percent/absolute change.
- Data sufficiency status.
- Upcoming obligations potentially affected.
- Explanation and assumptions.
- Button to open a what-if scenario.

### Screen 6: What-if simulator

- Income decrease slider/input.
- New expense input.
- Days off input.
- Expected payout delay input.
- Recalculated cash-flow and safe-to-spend.
- Compare baseline and scenario.

### Screen 7: AI copilot

- Text input and microphone.
- Language preference.
- Suggested prompts.
- Answer with supporting figures and calculation breakdown.
- Link to underlying records.

### Screen 8: ScamShield

- Paste suspicious message.
- Optional image upload if OCR is implemented.
- Risk indicators.
- Recommended safe steps.
- Report/verification guidance.

### Design principles

- Simple language and large readable figures.
- Low-friction input for workers who do not want to type much.
- Strong distinction between actual, estimated, and hypothetical data.
- Do not overuse charts; make the core number and explanation clear.
- Support low-bandwidth conditions where feasible.
- Accessible colour contrast and non-colour status labels.
- Avoid shame or blame in financial alerts.

---

## 17. Hackathon demo plan (4–5 minutes)

### Demo persona

Ravi is a gig worker who earns from food delivery and ride-hailing. He has variable earnings and upcoming rent/EMI commitments.

Use synthetic, internally consistent records. State that they are demo data.

### Example financial figures

| Item | Amount |
|---|---:|
| Available cash (user-entered demo value) | ₹4,500 |
| Expected next-week income (demo estimate) | ₹3,000 |
| Essential upcoming expenses | ₹5,200 |
| Chosen emergency reserve | ₹1,000 |
| Estimated discretionary amount | ₹1,300 |

Calculation:

`₹4,500 + ₹3,000 - ₹5,200 - ₹1,000 = ₹1,300`

If next-week expected income falls by 35%:

- Scenario income: ₹3,000 × 0.65 = ₹1,950.
- Scenario discretionary amount: ₹4,500 + ₹1,950 - ₹5,200 - ₹1,000 = ₹250.

These are illustrative figures for a demo, not a prediction about a real worker.

### Timed demo script

#### 0:00–0:35 — Introduce the problem

"A gig worker may work across several platforms. They can see payouts in different places, but they may not know their actual earnings after costs or whether a drop in income will affect the next rent or EMI payment. ShiftShield brings that financial picture together."

#### 0:35–1:10 — Unified income dashboard

- Open Ravi's sample profile.
- Show delivery and ride-hailing income sources.
- Add or import sample earnings.
- Show gross income, recorded work costs, and net earnings.

Say: "We do not just show the payout. We show what remains after the work-related costs the worker has recorded."

#### 1:10–1:55 — Income Shock Radar

- Load a sample dataset with recent earnings 35% below the earlier baseline.
- Show the alert and the comparison window.
- Explain that the alert is based on a configured threshold and available data.

Say: "We identify a change in the worker's own earning pattern and check whether upcoming commitments may be affected."

#### 1:55–2:45 — What-if simulator

- Set next-week income to fall by 35%.
- Show the result changing from ₹1,300 to ₹250.
- Open the calculation breakdown.

Say: "The worker can test a scenario before making a decision. The arithmetic is performed by our calculation engine, not guessed by the language model."

#### 2:45–3:25 — Voice financial copilot

Example utterance:

"Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?"

English meaning: "My income has decreased. Can I pay rent this month?"

- Show language recognition/transcription.
- Show tool call to the financial engine.
- Present a simple answer in the selected language if speech integration works.

#### 3:25–4:00 — ScamShield

- Paste a sample suspicious message asking the user to pay a small amount to unblock an account.
- Show warning indicators and recommended safe steps.
- State that the assessment is based on message indicators, not a guarantee.

#### 4:00–4:30 — Paytm integration concept

- Show a sample approved worker incentive event.
- Show the payout adapter in clearly labelled demo/sandbox mode.
- Show status transitions.
- Explain that live payouts require an authorised platform/merchant partnership and approved credentials.

#### 4:30–4:45 — Close

"ShiftShield does not simply help gig workers access another financial product. It helps them understand the money they earn, anticipate financial pressure, and make safer decisions."

---

## 18. Evaluation and testing plan

Judges should see working evidence, not just polished screens.

| Test | Expected evidence |
|---|---|
| Multi-source income | Totals across sources match known sample values |
| Duplicate import | Re-importing the same file does not double-count records |
| Expense classification | Work and household expenses remain separate |
| Net earnings | Results match independently calculated answers |
| Income Shock Radar | Configured dataset drop triggers an alert; stable data does not |
| Data sufficiency | Insufficient history produces no misleading alert |
| Scenario simulation | Outputs match the formula for different income/expense scenarios |
| Safe-to-spend | Formula, period, included items and assumptions are displayed |
| Voice intent extraction | Tested amounts, dates, and intents are extracted accurately enough for confirmation |
| Language response | Supported language output is understandable in the demo |
| ScamShield | Known scam indicators are identified and explained; benign messages are not automatically labelled safe |
| Consent | User can see and revoke a simulated/import-source permission |
| Paytm adapter | Sandbox/mock status is shown accurately; no mock success is called a live payment |
| Access control | One worker cannot view another worker's records |

### Metrics to report honestly

- Correctness of financial calculations on the test dataset.
- Income-shock detection precision/recall on labelled synthetic cases, if enough cases are prepared.
- Duplicate import prevention rate.
- Voice intent extraction accuracy on the small test set.
- Average response latency in the demo environment.
- Number of flows completed end-to-end.

Do not invent performance numbers. Report the test sample size and limitations.

---

## 19. Development plan and build order

### Phase 1 — Product foundation

1. Create repository and environment configuration.
2. Set up React Native app shell and FastAPI backend.
3. Define Pydantic schemas and database migrations.
4. Add worker onboarding and sample profiles.
5. Add income sources, earnings, expenses, and obligations.

### Phase 2 — Deterministic financial core

1. Implement income and expense calculations.
2. Implement net work earnings.
3. Implement cash-flow and safe-to-spend calculations.
4. Implement CSV import with preview and deduplication.
5. Add unit tests for arithmetic and edge cases.

### Phase 3 — Intelligence features

1. Implement income baseline calculation.
2. Implement Income Shock Radar rules.
3. Implement the what-if scenario engine.
4. Create explainable alert payloads.
5. Add dashboard visualisations.

### Phase 4 — Agentic and voice experience

1. Define LangGraph shared state and graph.
2. Add supervisor routing.
3. Add typed financial tools.
4. Add response generation grounded in tool outputs.
5. Add speech-to-text and text-to-speech if supported APIs/keys are available.
6. Add confirmation for ambiguous voice entries.

### Phase 5 — Safety and partner demo

1. Add ScamShield paste-text analysis.
2. Add consent screens and audit logs.
3. Add Paytm payout adapter interface.
4. Use a mock/sandbox provider unless authorised Paytm access exists.
5. Add clear transaction state labels.

### Phase 6 — Demo readiness

1. Prepare three synthetic worker profiles.
2. Prepare stable-income and income-shock datasets.
3. Verify all numeric outputs independently.
4. Rehearse the 4–5 minute demo.
5. Prepare architecture and competitor slides.
6. Prepare an honest limitations/future roadmap slide.

---

## 20. Risks and mitigation

| Risk | Why it matters | Mitigation |
|---|---|---|
| No platform API access | Cannot automatically retrieve gig-platform earnings | Manual entry, CSV imports, authorised partner adapters later |
| No Paytm credentials/approval | Cannot demonstrate a real payout | Use clearly labelled sandbox/mock adapter |
| Inaccurate income prediction | Could mislead workers | Start with explainable thresholds; show baseline and uncertainty |
| Incomplete expenses | Net earnings may be overstated | Label as net of recorded expenses; show missing-data warnings |
| Duplicate records | Income/expenses may be double-counted | Import IDs/hashes, review screen and deduplication tests |
| LLM arithmetic errors | Wrong financial advice | Deterministic calculation tools only |
| Voice transcription errors | Wrong amounts or payee/source | Confirm extracted amounts and entries before saving |
| Financial data exposure | Loss of trust and potential harm | Data minimisation, encryption, access control, audit logs, consent |
| Competitor overlap | Judges may challenge uniqueness | Position around the integrated workflow; validate competitor capabilities |
| Over-scoped MVP | Core functions may not work by demo day | Prioritise P0 features and limit integrations |

---

## 21. Research and validation still required

The concept is grounded in the team's initial review of gig-worker finance, digital payment trust, multilingual banking, and financial inclusion. The team should validate assumptions with users and current competitor products before finalising the pitch.

### User discovery

Interview at least 5–10 gig workers, ideally across different categories:

- Delivery partners.
- Cab/auto drivers.
- Freelancers.
- Home-service workers.

Ask neutral questions:

1. How many sources do you currently earn from?
2. How do you track total monthly income?
3. Which expenses are required to do your work?
4. How do you know how much money is available after upcoming commitments?
5. What happens when income is lower than usual?
6. Do you keep an emergency reserve? How do you decide its size?
7. Would you prefer voice or text for financial tasks? In which language?
8. Which financial app or method do you currently use?
9. Which information would you be comfortable entering or connecting to an app?
10. What would make you distrust an AI financial assistant?

Do not ask users to reveal account credentials, PINs, OTPs, or unnecessary private information.

### Competitor validation

For each competitor, check:

- Current website and product availability.
- Actual app screenshots and current feature set.
- Target customer segment.
- Supported languages.
- Available income/expense functions.
- Whether features are live, pilot-only, partner-dependent, or planned.
- Pricing and eligibility, if publicly available.

### Product validation hypotheses

- Workers want one place to understand all sources of income.
- Work-related expenses materially change how workers perceive their earnings.
- Workers find early warnings tied to upcoming commitments useful.
- Workers understand and trust a scenario simulator when its arithmetic is visible.
- Voice support improves accessibility for at least some target users.

These are hypotheses to test, not established facts about every gig worker.

---

## 22. Final feature priorities and product thesis

### Must-win experience

A worker can:

1. Add earnings from two or more sources.
2. Record work expenses and upcoming commitments.
3. See gross income and net earnings after recorded costs.
4. Receive a justified warning when recent earnings are materially below their baseline.
5. Ask what-if questions and see a verified calculation.
6. Understand the result through simple language or voice.

### Product thesis

> The gap is not only access to financial products. It is also the ability to understand irregular earnings, account for the costs of working, and prepare for financial changes. ShiftShield aims to make that financial picture understandable and actionable for gig workers.

### Final pitch line

**ShiftShield — Your AI financial safety net. Multiple income sources. One clear financial picture.**

---

## 23. Useful research and product links

These links were identified in the team's initial discussion. Recheck that they remain current and verify the specific feature claims before citing them in a formal submission.

### Competitor/product references

- KarmaLife / OnionLife: https://www.onionlife.in/
- Liwip: https://www.liwip.com/
- Ooru: https://ooru.finance/
- GigCash / BillMart launch material: https://www.billmart.com/press/pr-bm-gigcash.pdf
- Hello Ujjivan voice banking: https://www.ujjivansfb.bank.in/hello-ujjivan-mobile-banking
- Finviro App Store listing (validate current status and features): https://apps.apple.com/in/app/finviro-freelancer-finance/id6757522252
- Paytm UPI fraud-awareness article: https://paytm.com/blog/payments/upi/upi-frauds/

### Research papers/reports discussed

- Digital payment fraud preparedness in India (DOI link discussed): https://doi.org/10.1108/JFC-01-2024-0029
- Trust and adoption of digital financial services in India (DOI link discussed): https://doi.org/10.1111/ecno.12247
- AI-enhanced bilingual banking assistant (Scientific Reports, 2025): https://doi.org/10.1038/s41598-025-22569-z
- Multilingual conversational AI for financial assistance (arXiv): https://arxiv.org/abs/2512.01439
- DVARA literature review on finances of platform workers in India: https://dvararesearch.com/wp-content/uploads/2024/01/Literature-Review-Finances-of-Platform-Workers-in-India.pdf
- Bengaluru gig-worker financial lives research (DOI link discussed): https://doi.org/10.1177/09500170251343277
- RBI safeguards in digital payments discussion paper (link discussed): https://www.rbi.org.in/Scripts/PublicationsView.aspx?id=23810

### Research note

The links above are a starting bibliography inherited from the team's early research discussion. Do not treat this file as a completed systematic literature review, legal review, API integration guide, or independent audit of competitors. Confirm titles, authors, publication dates, current availability, and relevant findings before including formal citations in a submission.

---

## 24. Instructions for an AI coding assistant (e.g. Claude Code)

When using this document to build ShiftShield:

1. Treat this file as the current product requirements and product direction.
2. Build the P0 MVP before optional features.
3. Do not silently add lending, insurance underwriting, autonomous payments, or unauthorised platform scraping.
4. Keep the standalone app architecture. Paytm integration must be an adapter and must default to mock/sandbox mode until authorised credentials and approval exist.
5. Use deterministic Python functions for all financial arithmetic.
6. Use typed schemas for every agent tool and API request/response.
7. Preserve data provenance: manual, imported, partner-verified, estimated, or hypothetical.
8. Show the calculation and assumptions behind every financial summary or warning.
9. Require confirmation for ambiguous voice entries and before any consequential action.
10. Use synthetic data for development and the hackathon demo.
11. Add unit tests for calculations, scenario outcomes, data validation, and access control.
12. Do not claim an integration or feature works until it has been implemented and tested.
13. Document unsupported integrations and missing API credentials honestly.
14. Keep the interface simple, mobile-first, accessible, and suitable for workers with different digital-literacy levels.
15. At the end of each milestone, report files changed, features completed, tests run, test results, known limitations, and the next milestone.

**First implementation milestone:** create the app/backend foundation, data schema, synthetic worker profiles, multi-source income ledger, expense ledger, and deterministic net-earnings calculation. Do not start with the LLM chat interface.

---

*End of ShiftShield Product Knowledge & Hackathon Blueprint.*
