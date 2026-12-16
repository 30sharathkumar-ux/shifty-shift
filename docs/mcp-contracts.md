# ShiftShield Finance MCP Contracts (Phase 22)

## Server & Transport Options
- **Server:** `shiftshield-finance` built on the official `mcp` Python SDK (`MCPServer`).
- **Local In-Process / Stdio Transport:** Used by backend tests and local LangGraph copilot orchestration (`SecureFinanceMCPGateway`) binding worker identity strictly from the verified bearer token (`authenticate_mcp_token`).
- **Authenticated Remote Streamable HTTP:** Mounted via `MCPServer.streamable_http_app()` behind bearer-token verification (`mcp:read` scope required; no anonymous remote transport).

## Security Invariants
1. **14 Read-Only Tools Only:** Exposes strictly the 14 read-only tools (`get_daily_financial_summary`, `get_net_work_earnings`, `get_expense_breakdown`, `compare_platform_profitability`, `get_pending_settlements`, `get_transaction_evidence`, `get_financial_runway`, `get_income_forecast`, `simulate_financial_scenario`, `get_savings_progress`, `get_income_passport`, `get_insurance_coverage`, `get_disputed_transactions`, `get_consent_status`).
2. **Zero Ledger Mutations / Zero Unrestricted SQL / Zero Raw Mail:** No write tools exist in the MCP registry.
3. **Tenant Isolation:** Caller-supplied `worker_id` / `user_id` / `tenant_id` parameters are rejected (`MCPAuthorizationError`). Every query scopes strictly to the authenticated `Worker.id`.
4. **Timeout, Size Cap & Redacted Audit:** Invocations enforce `timeout_seconds`, `max_output_bytes`, `redact_metadata`, and log only tool name + status (never raw inputs or secrets).
