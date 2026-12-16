# ShiftShield Synthetic Evaluation & Acceptance Report (Phase 27)

> **Scope Disclaimer:** All quantitative benchmarks below come from deterministic, offline **synthetic fixtures** (`eval_synthetic_v1`). Synthetic evaluation verifies internal logic, bounds, and abstention guarantees; it must **not** be cited as real-world worker accuracy. No live bank/email data or external paid API keys are used in CI.

## 1. Evaluation & Acceptance Matrix

| Domain | Verification / Fixture Suite | Result & Guarantees |
|---|---|---|
| **Money & Decimal Boundaries** | `test_decimal_paise_precision_and_kolkata_midnight_boundaries`, `test_financial_engine.py`, `mobile/tests/planning.test.mjs` | Exact to paise (`Decimal` `ROUND_HALF_UP`, `0.01` increments); Asia/Kolkata (`UTC+05:30`) date boundary enforced |
| **Idempotency & Replay** | `test_document_sanitization_strips_controls_and_idempotency_replay`, `test_settlements.py`, `test_phase19_insurance_claims.py` | Zero duplicate earnings, settlements, or claim drafts on idempotency-key replay |
| **Reconciliation & Ledger Integrity** | `test_reconciliation.py`, `test_ledger_migration.py` | Unverified observations preserved; manual review required for ambiguous matches; false merges avoided |
| **Forecasting & Abstention** | `test_forecast_backtest_honesty_and_insufficient_data_abstention`, `test_forecasts.py` | Chronological walk-forward MAE computed alongside naive baseline; uses `sparse_fallback` / `disabled_inadequate_quality` when active history is insufficient |
| **Classification / ScamShield (`eval_synthetic_v1`)** | `test_synthetic_scamshield_classification_eval_v1` | Synthetic fixture set (3 high-risk scam prompts, 3 benign ledger prompts): `TP=3, TN=3, FP=0, FN=0`; `is_guaranteed_safe=False` always preserved |
| **MCP & LangGraph Grounding** | `test_phase22_mcp_server.py`, `test_phase23_langgraph_mcp.py`, `test_phase24_multilingual_journeys.py` | Numerical equality with REST verified; cross-tenant/unauthorized tool requests rejected; abstains without estimating on MCP failure; 4 languages (`en`/`kn`/`hi`/`ml`) + ambiguity clarification |
| **Notifications & Scheduler** | `test_phase26_jobs_and_notifications.py` | Durable DB lease blocks competing scheduler double-send; quiet hours, daily limit, revoked consent, and amount-redacted lock screen enforced |
| **Mobile Frontend** | `mobile/package.json` (`tsc --noEmit`, `npm test`, `npx expo export --platform web`) | Zero TypeScript errors; `35/35` unit tests passing; web bundle compiles cleanly |

## 2. Known Environment Skips (Local SQLite vs PostgreSQL)

- When running the backend suite against local SQLite without `TEST_POSTGRES_URL`, **2 PostgreSQL advisory/lock concurrency tests** skip gracefully. Running against PostgreSQL executes them without skipping.
