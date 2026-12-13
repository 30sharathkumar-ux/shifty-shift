# ShiftShield engineering report

This file covers the original six milestones. See [the upgrade report](UPGRADES.md) for subsequent changes and current limitations.

This tracks sections 18, 19 and 24 of the supplied blueprint. The project started with the blueprint alone. The milestone counts below record the cumulative pytest results during implementation. The final suite includes additional integration and boundary tests.

## 1. Foundation

**Files** include `db.mjs`, `start.ps1`, the dependency manifests and lockfiles, `backend/001.sql`, `db.py`, `models.py`, `main.py`, `sample.py`, `mobile/index.js`, `api.ts`, `App.tsx`, `Forms.tsx`, `ui.tsx` and `tests/test_foundation.py`.

The Expo React Native app and FastAPI service support anonymous demo registration, source creation, work categories, English or Kannada copilot preference, dated income and expenses, recurring bills and account deletion. PostgreSQL uses UUIDs and fixed decimal money. One ledger table distinguishes income, work, household and bill entries. Worker settings store the cash snapshot, expected inflows and reserve. Events carry consent history and mock payout statuses. The API derives the worker from the bearer token and restricts source relationships with a composite foreign key.

**Verification** passed 1 test exercising access boundaries, invalid entries, profile creation, deletion and token invalidation. UI checks followed in phase 6. There is no recovery or production authentication. The next milestone was the calculation engine.

## 2. Financial core

**Files** include `backend/finance.py`, `imports.py`, `mobile/Forms.tsx`, `demo/shifts.csv` and `tests/test_finance.py`.

Python Decimal functions total earnings and costs. The seven-day plan includes selected bills, expected funds and reserve. Preview uses a database savepoint that rolls back. Import confirms the batch and uses a unique constraint. Consent enforcement arrived here because CSV handling depends on it.

**Verification** passed 4 cumulative tests. Known-answer checks cover decimal tips, bonuses and fees, negative net earnings, missing plan inputs, monthly recurrence and duplicate import. Different references represent separate shifts. No automatic bank reconciliation takes place. The next milestone was historical comparison and scenarios.

## 3. Radar and simulator

**Files** include `backend/insights.py`, `mobile/Dashboard.tsx`, `Forms.tsx` and `tests/test_insights.py`.

The dashboard shows daily gross bars, source totals, net earnings and upcoming commitments. The simulator combines percentage loss, days off, fixed reductions, delayed receipts, new costs and a changed reserve. The API returns baseline and hypothetical outputs separately.

**Verification** passed 8 cumulative tests. Ravi triggered an alert, Meera stayed stable and Asha had insufficient data. Zero baselines suppress percentages. A 35% loss changes the ₹3,000 estimate to ₹1,950 and leaves ₹250. The history requirement is conservative for part-time work. Alerts and scenarios are transient. The next milestone was the copilot.

## 4. Copilot and voice controls

**Files** include `backend/copilot.py`, `mobile/Ask.tsx`, `tests/test_agent.py` and `mobile/speech-test.mjs`.

LangGraph uses a rule-based supervisor, typed questions and results, read-only financial functions and English or Kannada templates. A draft opens in the normal reviewed entry flow. Browser speech controls are optional. No hosted model or speech API key is required.

**Verification** passed 9 cumulative tests. All three scripted text transcripts produced the expected amount, day and entry kind. The test also checked the Kannada response, a missing amount and unchanged ledger. A separate Edge mock verified Kannada speech input and output wiring, English expense review, cancellation and a blank date when omitted. These checks cannot measure microphone recognition, voice availability or human language comprehension. Compound entries require separate questions. The next milestone was safety and partner simulation.

## 5. Safety and mock partner

**Files** include `backend/safety.py`, `imports.py`, `mobile/Safety.tsx`, `App.tsx` and `tests/test_safety.py`.

ScamShield explains text patterns, including payment pressure and account threats. Profile provides CSV permission controls, recent events and a mock incentive simulation. The provider records requested, approved, initiated and terminal states. Only the demo provider exists.

**Verification** passed 12 cumulative tests. Suspicious and benign examples, both mock outcomes, terminal state retries, status isolation and unchanged earnings passed. The app stores no raw scan or audio history. There is no fraud guarantee, OCR or live Paytm access. The next milestone was demo readiness.

## 6. Demo readiness

**Files** include `mobile/Briefing.tsx`, `smoke.mjs`, `speech-test.mjs`, `tests/test_rehearsal.py`, `test_integrity.py`, `README.md`, this report and the screenshots and presenter guide in `demo/`.

**Verification** passed 20 pytest cases against PostgreSQL, Ruff, pip dependency checks, TypeScript, Expo web export and Android bundle export. Independent integer-paise expectations check the three profiles and six loss percentages each for Ravi and Meera. Additional tests verify simultaneous duplicate imports, failed batch rollback, import size, missing data, confirmation, recurrence boundaries and the 20-source limit.

| Synthetic profile | Gross over 7 days | Work costs | Household separately | Net | Daily gross change | Estimated discretionary funds |
|---|---:|---:|---:|---:|---:|---:|
| Ravi | ₹4,550 | ₹450 | ₹300 | ₹4,100 | −35% | ₹1,300 |
| Meera | ₹7,000 | ₹450 | ₹300 | ₹6,550 | 0% | ₹1,300 |
| Asha | ₹1,600 | ₹450 | ₹300 | ₹1,150 | Insufficient data | Missing inputs |

The expanded Edge run covered the slides, sample dashboard, scenario comparison, Kannada text, ScamShield, mock partner flow, CSV access, file selection and duplicate preview, expense recording, custom signup, manual earnings and deletion. One local run averaged 76 ms across 24 API requests, measured from browser request timing. This is a single-machine observation. An initial 404 during web export cleared after rebuilding and restarting. Mobile screenshots use a 390 × 844 viewport. The desktop screenshot includes the test's additional ₹120 work expense.

The next validation step is a supervised device trial with synthetic examples. Check real Kannada speech quality, missing workdays and whether workers understand the difference between historical earnings and projected cash. Production deployment would require access lifecycle controls, secure hosting, encrypted storage and a privacy review. Any live provider requires independent authorisation.

The 285-second paced Edge rehearsal passed on 13 December 2026. Automated cues ran at 35, 70, 115, 165, 205, 240, 270 and 285 seconds, followed by the remaining browser checks. This run used Kannada text without live narration.
