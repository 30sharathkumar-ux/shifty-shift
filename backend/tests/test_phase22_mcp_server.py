"""Phase 22 tests: Secure Finance MCP Server, Tool Parity, Isolation, Injection & Limits."""

from decimal import Decimal
import uuid

import anyio
import pytest

from app.mcp import (
    READ_ONLY_TOOLS,
    MCPAuthorizationError,
    MCPTimeoutError,
    MCPToolError,
    SecureFinanceMCPGateway,
)
from test_ledger_contracts import API, setup_worker
from test_profitability import ledger_entry


def test_mcp_tool_discovery_and_rest_parity(client, db_session):
    headers, source, _ = setup_worker(client, "mcp-worker")
    token = headers["Authorization"].split(" ", 1)[1]

    ledger_entry(client, headers, "earnings", "2026-12-10", "900.00", source_id=source["id"])
    ledger_entry(client, headers, "expenses", "2026-12-10", "150.00")

    gateway = SecureFinanceMCPGateway()
    cfg = client.app.state.settings

    async def _run():
        tools = await gateway.list_tools()
        names = {t["name"] for t in tools}
        assert names == READ_ONLY_TOOLS
        assert len(names) == 14

        daily = await gateway.invoke_tool(
            db=db_session,
            bearer_token=token,
            tool_name="get_daily_financial_summary",
            arguments={"local_date": "2026-12-10"},
            settings=cfg,
        )
        net = await gateway.invoke_tool(
            db=db_session,
            bearer_token=token,
            tool_name="get_net_work_earnings",
            arguments={},
            settings=cfg,
        )
        fc = await gateway.invoke_tool(
            db=db_session,
            bearer_token=token,
            tool_name="get_income_forecast",
            arguments={"horizon_days": 14},
            settings=cfg,
        )
        pp = await gateway.invoke_tool(
            db=db_session,
            bearer_token=token,
            tool_name="get_income_passport",
            arguments={"start_date": "2026-12-01", "end_date": "2026-12-15"},
            settings=cfg,
        )
        return daily, net, fc, pp

    daily, net, fc, pp = anyio.run(_run)

    # Exact numerical equality with REST endpoints
    rest_daily = client.get(
        f"{API}/summary/recorded-activity",
        headers=headers,
        params={"start_date": "2026-12-10", "end_date": "2026-12-10"},
    ).json()
    rest_net = client.get(f"{API}/summary/net-earnings", headers=headers).json()
    rest_fc = client.get(f"{API}/forecasts", headers=headers, params={"horizon_days": 14}).json()["preview"]
    rest_pp = client.get(
        f"{API}/passport",
        headers=headers,
        params={"period_start": "2026-12-01", "period_end": "2026-12-15"},
    ).json()

    assert Decimal(daily["earned_income"]["amount"]) == Decimal(rest_daily["earned_income"]["amount"]) == Decimal("900.00")
    assert Decimal(daily["net_work_earnings"]["amount"]) == Decimal(rest_daily["net_work_earnings"]["amount"]) == Decimal("750.00")
    assert Decimal(net["net_work_earnings"]) == Decimal(rest_net["net_work_earnings"]) == Decimal("750.00")
    assert fc["data_snapshot_hash"] == rest_fc["data_snapshot_hash"]
    assert Decimal(pp["net_work_earnings"]) == Decimal(rest_pp["net_work_earnings"]) == Decimal("750.00")


def test_mcp_auth_scope_cross_tenant_injection_and_limits(client, db_session):
    headers_a, source_a, _ = setup_worker(client, "mcp-a")
    headers_b, _, _ = setup_worker(client, "mcp-b")
    token_a = headers_a["Authorization"].split(" ", 1)[1]
    token_b = headers_b["Authorization"].split(" ", 1)[1]

    tx_id_a = ledger_entry(client, headers_a, "earnings", "2026-12-11", "450.00", source_id=source_a["id"])
    gateway = SecureFinanceMCPGateway()
    cfg = client.app.state.settings

    async def _checks():
        # Unauthenticated rejected
        with pytest.raises(MCPAuthorizationError):
            await gateway.invoke_tool(db=db_session, bearer_token="", tool_name="get_consent_status", settings=cfg)

        # Unauthorized scope rejected
        with pytest.raises(MCPAuthorizationError):
            await gateway.invoke_tool(
                db=db_session,
                bearer_token=token_a,
                tool_name="get_consent_status",
                allowed_scopes=frozenset({"other:only"}),
                settings=cfg,
            )

        # Cross-tenant canonical_id rejected
        with pytest.raises(MCPToolError):
            await gateway.invoke_tool(
                db=db_session,
                bearer_token=token_b,
                tool_name="get_transaction_evidence",
                arguments={"canonical_id": tx_id_a},
                settings=cfg,
            )

        # Prompt-injection / worker_id override rejected
        with pytest.raises(MCPAuthorizationError):
            await gateway.invoke_tool(
                db=db_session,
                bearer_token=token_b,
                tool_name="get_net_work_earnings",
                arguments={"worker_id": source_a["worker_id"]},
                settings=cfg,
            )

        # Disallowed write/SQL tool rejected
        with pytest.raises(MCPAuthorizationError):
            await gateway.invoke_tool(
                db=db_session,
                bearer_token=token_a,
                tool_name="execute_sql_mutation",
                arguments={"sql": "DROP TABLE workers"},
                settings=cfg,
            )

        # Timeout enforced
        with pytest.raises(MCPTimeoutError):
            await gateway.invoke_tool(
                db=db_session,
                bearer_token=token_a,
                tool_name="get_net_work_earnings",
                timeout_seconds=0.0,
                settings=cfg,
            )

    anyio.run(_checks)
