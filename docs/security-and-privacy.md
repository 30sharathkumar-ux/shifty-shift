# ShiftShield Security, Privacy & Release Gate Review (Phase 28)

## 1. Threat Model & Implemented Controls

| Threat Vector | Control Implemented | Verification |
|---|---|---|
| **Credential & Token Leakage** | `redact_metadata` scrubs `access_token`, `refresh_token`, `authorization`, `bearer`, `password`, `otp`, `upi_pin`; cookies stripped; sessions revocable via `DELETE /auth/sessions/{id}`; lock-screen notifications omit Rupee figures by default | `test_phase28_security_privacy.py`, `test_auth_security.py`, `test_phase26_jobs_and_notifications.py` |
| **Cross-Worker Access (IDOR)** | Every endpoint injects `get_current_worker` from verified session/Auth0 token; `ensure_worker_access` checks ownership; `reject_worker_selector` rejects caller `worker_id` overrides; MCP forbids caller tenant selectors | `test_auth_security.py::test_protected_route_inventory`, `test_phase28_security_privacy.py`, `test_phase22_mcp_server.py` |
| **Prompt Injection & Excessive AI Agency** | LangGraph routes via `CopilotMCPAdapter` with strict per-intent read-only tool allowlists (`INTENT_ALLOWED_MCP_TOOLS`), Pydantic `extra="forbid"` arg schemas rejecting SQL/URLs/directives, untrusted-text sanitization, and explicit user confirmation before any ledger write | `test_phase23_langgraph_mcp.py`, `test_phase4_copilot_and_voice.py` |
| **Consent Bypass & Retention Drift** | Granular per-source consent (`ConsentRecord`); revoking consent stops sync/ingestion & proactive notifications; Income Passport exports expire & revoke immediately; raw evidence deletion supported (`DELETE /ledger/inbox/evidence/{id}`) | `test_phase26_jobs_and_notifications.py`, `test_passport.py`, `test_trust_evidence.py` |
| **Financial & Legal Misrepresentation** | External connectors (`gmail_enabled=False`, `live_lending_enabled=False`) default OFF; ShiftShield discloses clearly it is not a bank, NBFC, insurer, or payment aggregator; `ScamShield` always sets `is_guaranteed_safe=False` | Verified across `CreditReadinessPanel`, `InsuranceClaimsPanel`, and backend schemas |

## 2. Dependency & Licensing Notes

- Core dependencies (`FastAPI`, `SQLAlchemy`, `Alembic`, `Pydantic`, `LangGraph`, official `mcp==2.3.0`, `Expo`/`React Native`) are permissive MIT/BSD/Apache-2.0 compatible packages. Run `pip-audit` and `npm audit` in CI before releasing beyond sandbox.

## 3. Release Gates (README Section 13)

> **Honesty Statement:** Completing Phases 00–29 satisfies engineering and synthetic readiness gates (**G0–G3**). **G4–G6 remain BLOCKED** for live user data or regulated financial integrations until external legal, privacy, partner-credential, and operational sign-off are completed.

| Gate | Status | Evidence & Blocking Conditions |
|---|---|---|
| **G0 — Local Baseline** | Satisfied (Synthetic) | Reproducible setup & baseline verification recorded |
| **G1 — Ledger Integrity** | Satisfied (Synthetic) | Decimal paise tests, idempotency, reconciliation, and privacy tests passing |
| **G2 — Synthetic BFSI** | Satisfied (Synthetic) | End-to-end synthetic worker journey across forecasts, twin, passport, credit sandbox, insurance, savings, and trust |
| **G3 — AI Safety** | Satisfied (Synthetic) | Read-only MCP allowlists, prompt injection neutralization, deterministic formatting, abstention on failure |
| **G4 — Connector Readiness** | **BLOCKED (Manual Review Required)** | Requires approved Google Gmail restricted-scope verification / OAuth review, Android Play declaration if native share/SMS expanded, encrypted secret KMS |
| **G5 — Live Financial Services** | **BLOCKED (Manual Review Required)** | Requires regulated NBFC/insurer/AA contracts, partner agreements, legal & RBI/IRDAI compliance sign-off; flags kept OFF |
| **G6 — Operations & Prod Launch** | **BLOCKED for Live Data (Staging Ready)** | Production backup/restore drill against managed PostgreSQL, TLS edge audit, on-call security incident response sign-off required before real user launch |
