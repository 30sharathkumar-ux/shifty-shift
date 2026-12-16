"""Scoped Read-Only Finance MCP Server using the official Python MCP SDK (Phase 22)."""

from collections import defaultdict
import contextvars
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import uuid

import anyio
from fastapi import HTTPException
from mcp.server.mcpserver import MCPServer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.routes.forecasts import _load_worker_inputs as _load_forecast_inputs
from app.api.routes.summary import activity_posting, activity_rows, get_net_earnings_summary
from app.core.database import SessionLocal
from app.models.ledger import (
    CanonicalTransaction,
    FinancialEvidence,
    PlatformSettlement,
    TransactionCandidate,
)
from app.models.ledger_backfill_v1 import KOLKATA
from app.models.tables import (
    ConsentRecord,
    Earning,
    Expense,
    Obligation,
    SavingsGoal,
    Worker,
    utcnow,
)
from app.schemas.intelligence import WhatIfScenarioRequest
from app.schemas.savings import SavingsRunwayPlanRequest
from app.services import profitability, reconciliation, settlements
from app.services.audit import record_audit_event, redact_metadata
from app.services.financial_engine import (
    DetailedObligationInput,
    ReserveInput,
    calculate_recorded_activity,
    quantize_money,
)
from app.services.forecasting import ForecastEarningPoint, ForecastExpensePoint, generate_forecast
from app.services.grievance_cases import list_cases
from app.services.insurance import get_coverage_inventory
from app.services.passport import build_passport_preview
from app.services.savings_runway import compute_savings_runway
from app.services.scenarios import run_what_if_calculation
from app.mcp.auth import MCPAuthorizationError, MCPWorkerContext, authenticate_mcp_token

READ_ONLY_TOOLS = frozenset(
    {
        "get_daily_financial_summary",
        "get_net_work_earnings",
        "get_expense_breakdown",
        "compare_platform_profitability",
        "get_pending_settlements",
        "get_transaction_evidence",
        "get_financial_runway",
        "get_income_forecast",
        "simulate_financial_scenario",
        "get_savings_progress",
        "get_income_passport",
        "get_insurance_coverage",
        "get_disputed_transactions",
        "get_consent_status",
    }
)

_CURRENT_CTX: contextvars.ContextVar[tuple[Session, MCPWorkerContext] | None] = contextvars.ContextVar(
    "shiftshield_mcp_ctx", default=None
)


class MCPToolError(RuntimeError):
    """Raised when an MCP tool call fails validation, size limit, or domain execution."""


class MCPTimeoutError(TimeoutError):
    """Raised when an MCP tool call exceeds its execution timeout."""


def _require_ctx() -> tuple[Session, Worker]:
    pair = _CURRENT_CTX.get()
    if pair is None:
        raise MCPAuthorizationError("Unauthenticated MCP invocation context")
    return pair[0], pair[1].worker


def _parse_date(raw: str | None, default: date) -> date:
    if not raw:
        return default
    return date.fromisoformat(raw.strip())


def build_finance_mcp_server() -> MCPServer:
    """Construct the read-only ShiftShield Finance MCP server with 14 scoped tools."""
    mcp = MCPServer("shiftshield-finance")

    @mcp.tool()
    def get_daily_financial_summary(local_date: str | None = None) -> dict:
        """Return earned, received, work costs, net earnings, and coverage for one India-time local date."""
        db, worker = _require_ctx()
        target = _parse_date(local_date, utcnow().astimezone(KOLKATA).date())
        with activity_rows(db, worker, target, target, "INR") as rows:
            act = calculate_recorded_activity(
                (activity_posting(r) for r in rows),
                start_date=target,
                end_date=target,
                currency="INR",
            )
        return act.model_dump(mode="json")

    @mcp.tool()
    def get_net_work_earnings(start_date: str | None = None, end_date: str | None = None) -> dict:
        """Return gross earnings, deductions, work costs, and net work earnings for a date window."""
        db, worker = _require_ctx()
        s_dt = (
            datetime.fromisoformat(start_date).replace(tzinfo=KOLKATA)
            if start_date
            else None
        )
        e_dt = (
            datetime.fromisoformat(end_date).replace(tzinfo=KOLKATA)
            if end_date
            else None
        )
        summary = get_net_earnings_summary(
            start_date=s_dt,
            end_date=e_dt,
            currency="INR",
            current_worker=worker,
            db=db,
        )
        return summary.model_dump(mode="json")

    @mcp.tool()
    def get_expense_breakdown(
        start_date: str | None = None,
        end_date: str | None = None,
        category: str | None = None,
    ) -> dict:
        """Return classified expense totals and unallocated work costs within a bounded range."""
        db, worker = _require_ctx()
        end = _parse_date(end_date, utcnow().astimezone(KOLKATA).date())
        start = _parse_date(start_date, end - timedelta(days=29))
        rows = db.scalars(select(Expense).where(Expense.worker_id == worker.id)).all()
        by_cat: dict[tuple[str, str], Decimal] = defaultdict(lambda: Decimal("0.00"))
        for r in rows:
            d = r.spent_at.date()
            if start <= d <= end:
                if category and r.category.lower() != category.strip().lower():
                    continue
                by_cat[(r.category, r.expense_type)] += r.amount
        items = [
            {"category": cat, "expense_type": etype, "amount": str(quantize_money(amt))}
            for (cat, etype), amt in sorted(by_cat.items())
        ]
        return {
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "currency": "INR",
            "categories": items,
            "total": str(quantize_money(sum(by_cat.values(), Decimal("0.00")))),
        }

    @mcp.tool()
    def compare_platform_profitability(
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> dict:
        """Compare worker-recorded platform net earnings, hours, and uncertainty."""
        db, worker = _require_ctx()
        end = _parse_date(end_date, utcnow().astimezone(KOLKATA).date())
        start = _parse_date(start_date, end - timedelta(days=29))
        report = profitability.report(db, worker, start, end)
        return report.model_dump(mode="json")

    @mcp.tool()
    def get_pending_settlements(status_filter: str | None = None) -> dict:
        """Return expected platform payouts, linked receipts, due dates, and remaining difference."""
        db, worker = _require_ctx()
        rows = db.scalars(
            select(PlatformSettlement).where(PlatformSettlement.worker_id == worker.id)
        ).all()
        pairs = reconciliation.allocations(db, worker.id) if rows else {}
        items = []
        for s in rows:
            v = settlements.view(db, worker, s, pairs)
            if status_filter and v.status != status_filter:
                continue
            items.append(v.model_dump(mode="json"))
        return {"count": len(items), "settlements": items}

    @mcp.tool()
    def get_transaction_evidence(canonical_id: str) -> dict:
        """Return redacted provenance and review status for one worker-owned canonical transaction."""
        db, worker = _require_ctx()
        try:
            tx_uuid = uuid.UUID(canonical_id)
        except ValueError as exc:
            raise MCPToolError("Invalid canonical transaction ID") from exc

        tx = db.scalar(
            select(CanonicalTransaction).where(
                CanonicalTransaction.id == tx_uuid,
                CanonicalTransaction.worker_id == worker.id,
            )
        )
        if tx is None:
            raise MCPToolError("Canonical transaction not found")

        members = reconciliation.members(db, worker.id, tx.id)
        evidences = []
        for cand in members:
            ev = cand.evidence
            if ev and ev.available:
                evidences.append(
                    {
                        "candidate_id": str(cand.id),
                        "provenance": ev.provenance,
                        "parser_version": ev.parser_version,
                        "observed_at": ev.observed_at.isoformat(),
                        "sanitized_fields": redact_metadata(ev.sanitized_fields or {}),
                    }
                )
        return {
            "transaction_id": str(tx.id),
            "economic_type": tx.economic_type,
            "amount": str(quantize_money(tx.amount)),
            "currency": tx.currency,
            "provenance": tx.provenance,
            "review_state": tx.review_state,
            "evidence_count": len(evidences),
            "evidence": evidences,
        }

    @mcp.tool()
    def get_financial_runway(
        daily_essentials_override: str | None = None,
        reserve_override: str | None = None,
    ) -> dict:
        """Return estimated reserve runway days, unpaid obligations, and missing data flags."""
        db, worker = _require_ctx()
        req = SavingsRunwayPlanRequest(
            daily_essentials_override=(
                Decimal(daily_essentials_override) if daily_essentials_override is not None else None
            ),
            reserve_override=(Decimal(reserve_override) if reserve_override is not None else None),
        )
        reserves = db.scalars(select(SavingsGoal).where(SavingsGoal.worker_id == worker.id)).all()
        expenses = db.scalars(select(Expense).where(Expense.worker_id == worker.id)).all()
        obligations = db.scalars(select(Obligation).where(Obligation.worker_id == worker.id)).all()
        earnings = db.scalars(select(Earning).where(Earning.worker_id == worker.id)).all()
        out = compute_savings_runway(
            worker_id=worker.id,
            is_synthetic=worker.is_synthetic,
            currency="INR",
            reserves=reserves,
            expenses=expenses,
            obligations=obligations,
            earnings_points=[
                ForecastEarningPoint(
                    earned_date=e.earned_at.date(),
                    net_of_deductions=max(
                        Decimal("0.00"),
                        e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
                    ),
                    currency=e.currency,
                )
                for e in earnings
            ],
            expense_points=[
                ForecastExpensePoint(
                    spent_date=x.spent_at.date(),
                    amount=x.amount,
                    expense_type=x.expense_type,
                    currency=x.currency,
                )
                for x in expenses
            ],
            req=req,
        )
        return out.model_dump(mode="json")

    @mcp.tool()
    def get_income_forecast(horizon_days: int = 14) -> dict:
        """Return bounded backtested income & work-cost forecast intervals."""
        db, worker = _require_ctx()
        bounded_h = max(1, min(60, int(horizon_days)))
        earnings, expenses, settlements_pts, obligations = _load_forecast_inputs(db, worker)
        fc = generate_forecast(
            worker_id=worker.id,
            is_synthetic=worker.is_synthetic,
            horizon_days=bounded_h,
            currency="INR",
            earnings=earnings,
            expenses=expenses,
            pending_settlements=settlements_pts,
            obligations=obligations,
        )
        return fc.model_dump(mode="json")

    @mcp.tool()
    def simulate_financial_scenario(
        available_cash: str,
        baseline_expected_income: str,
        period_days: int = 7,
        income_drop_pct: str = "0.00",
        demand_drop_pct: str = "0.00",
        days_off: int = 0,
        unexpected_expense: str = "0.00",
        delayed_payout_amount: str = "0.00",
    ) -> dict:
        """Run a read-only hypothetical what-if scenario without mutating ledger rows."""
        db, worker = _require_ctx()
        obligations = db.scalars(select(Obligation).where(Obligation.worker_id == worker.id)).all()
        reserves = db.scalars(select(SavingsGoal).where(SavingsGoal.worker_id == worker.id)).all()
        req = WhatIfScenarioRequest(
            scenario_type="mcp_read_only_simulation",
            available_cash=Decimal(available_cash),
            baseline_expected_income=Decimal(baseline_expected_income),
            period_days=max(1, min(90, int(period_days))),
            income_drop_pct=Decimal(income_drop_pct),
            demand_drop_pct=Decimal(demand_drop_pct),
            days_off=max(0, int(days_off)),
            unexpected_expense=Decimal(unexpected_expense),
            delayed_payout_amount=Decimal(delayed_payout_amount),
            persist_run=False,
        )
        out = run_what_if_calculation(
            worker_id=worker.id,
            request=req,
            obligations=[
                DetailedObligationInput(
                    title=o.title,
                    category=o.category,
                    amount=o.amount,
                    currency=o.currency,
                    due_date=o.due_date,
                    is_essential=o.is_essential,
                    status=o.status,
                )
                for o in obligations
            ],
            reserves=[
                ReserveInput(target_amount=g.target_amount, currency=g.currency, goal_name=g.goal_name)
                for g in reserves
            ],
        )
        return out.model_dump(mode="json")

    @mcp.tool()
    def get_savings_progress(goal_id: str | None = None) -> dict:
        """Return worker-owned savings reserve progress and targets."""
        db, worker = _require_ctx()
        query = select(SavingsGoal).where(SavingsGoal.worker_id == worker.id)
        if goal_id:
            try:
                gid = uuid.UUID(goal_id)
            except ValueError as exc:
                raise MCPToolError("Invalid goal_id") from exc
            query = query.where(SavingsGoal.id == gid)
        goals = db.scalars(query.order_by(SavingsGoal.created_at.asc())).all()
        if goal_id and not goals:
            raise MCPToolError("Savings goal not found")
        return {
            "goals": [
                {
                    "id": str(g.id),
                    "goal_name": g.goal_name,
                    "current_amount": str(quantize_money(g.current_amount)),
                    "target_amount": str(quantize_money(g.target_amount)),
                    "currency": g.currency,
                }
                for g in goals
            ]
        }

    @mcp.tool()
    def get_income_passport(start_date: str | None = None, end_date: str | None = None) -> dict:
        """Return redacted Income Passport summary preview (never writes or shares externally)."""
        db, worker = _require_ctx()
        end = _parse_date(end_date, utcnow().astimezone(KOLKATA).date())
        start = _parse_date(start_date, end - timedelta(days=29))
        pv = build_passport_preview(db, worker=worker, start_date=start, end_date=end, currency="INR")
        return pv.model_dump(mode="json")

    @mcp.tool()
    def get_insurance_coverage(policy_id: str | None = None) -> dict:
        """Return worker coverage inventory, expiry status, and duplicate warnings."""
        db, worker = _require_ctx()
        inv = get_coverage_inventory(db, worker=worker)
        if policy_id:
            filtered = [p for p in inv.policies if str(p.id) == policy_id]
            if not filtered:
                raise MCPToolError("Insurance policy not found")
            inv = inv.model_copy(update={"policies": filtered})
        return inv.model_dump(mode="json")

    @mcp.tool()
    def get_disputed_transactions(status_filter: str | None = None) -> dict:
        """Return persistent grievance and dispute cases with next official steps."""
        db, worker = _require_ctx()
        cases = list_cases(db, worker_id=worker.id)
        if status_filter:
            cases = [c for c in cases if c.status == status_filter]
        return {"count": len(cases), "cases": [c.model_dump(mode="json") for c in cases]}

    @mcp.tool()
    def get_consent_status() -> dict:
        """Return scoped consent status per data source for the signed-in worker."""
        db, worker = _require_ctx()
        rows = db.scalars(
            select(ConsentRecord)
            .where(ConsentRecord.worker_id == worker.id)
            .order_by(ConsentRecord.granted_at.desc())
        ).all()
        return {
            "consents": [
                {
                    "id": str(c.id),
                    "data_source": c.data_source,
                    "purpose": c.purpose,
                    "consent_status": c.consent_status,
                    "granted_at": c.granted_at.isoformat(),
                    "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
                }
                for c in rows
            ]
        }

    return mcp


class SecureFinanceMCPGateway:
    """Authenticated, rate-limited, timeout-bounded wrapper around ShiftShield's MCP server."""

    def __init__(
        self,
        *,
        timeout_seconds: float = 5.0,
        max_output_bytes: int = 65536,
    ) -> None:
        self.server = build_finance_mcp_server()
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

    async def list_tools(self) -> list[dict]:
        tools = await self.server.list_tools()
        return [{"name": t.name, "description": t.description} for t in tools]

    async def invoke_tool(
        self,
        *,
        db: Session,
        bearer_token: str,
        tool_name: str,
        arguments: dict | None = None,
        allowed_scopes: frozenset[str] | None = None,
        timeout_seconds: float | None = None,
        settings=None,
    ) -> dict:
        ctx = authenticate_mcp_token(
            db,
            bearer_token=bearer_token,
            required_scope="mcp:read",
            allowed_scopes=allowed_scopes,
            settings=settings,
        )
        if tool_name not in READ_ONLY_TOOLS:
            record_audit_event(
                db,
                worker_id=ctx.worker.id,
                actor_type="mcp",
                event_type="mcp_tool_denied",
                resource_type="mcp_tool",
                resource_id=tool_name,
                event_metadata={"reason": "tool_not_allowlisted"},
            )
            db.commit()
            raise MCPAuthorizationError(f"Tool '{tool_name}' is not in the read-only MCP registry")

        clean_args = dict(arguments or {})
        forbidden_keys = {"worker_id", "user_id", "tenant_id", "sub"} & set(clean_args.keys())
        if forbidden_keys:
            raise MCPAuthorizationError("Caller-supplied worker/tenant selectors are forbidden in MCP arguments")

        tok = _CURRENT_CTX.set((db, ctx))
        timeout = timeout_seconds if timeout_seconds is not None else self.timeout_seconds
        try:
            with anyio.fail_after(timeout):
                raw_result = await self.server.call_tool(tool_name, clean_args)
        except TimeoutError as exc:
            record_audit_event(
                db,
                worker_id=ctx.worker.id,
                actor_type="mcp",
                event_type="mcp_tool_timeout",
                resource_type="mcp_tool",
                resource_id=tool_name,
                event_metadata={"timeout_seconds": timeout},
            )
            db.commit()
            raise MCPTimeoutError(f"MCP tool '{tool_name}' timed out after {timeout}s") from exc
        except (MCPAuthorizationError, MCPToolError):
            raise
        except Exception as exc:
            record_audit_event(
                db,
                worker_id=ctx.worker.id,
                actor_type="mcp",
                event_type="mcp_tool_failed",
                resource_type="mcp_tool",
                resource_id=tool_name,
                event_metadata={"error_type": type(exc).__name__},
            )
            db.commit()
            raise MCPToolError(f"MCP tool '{tool_name}' failed: {type(exc).__name__}") from exc
        finally:
            _CURRENT_CTX.reset(tok)

        # Extract JSON dict from MCP CallToolResult / structuredContent
        if getattr(raw_result, "isError", False):
            err_txt = ""
            if getattr(raw_result, "content", None):
                err_txt = getattr(raw_result.content[0], "text", "")
            raise MCPToolError(err_txt or f"MCP tool '{tool_name}' returned error")

        structured = getattr(raw_result, "structuredContent", None)
        if structured is None and getattr(raw_result, "content", None):
            txt = getattr(raw_result.content[0], "text", "{}")
            structured = json.loads(txt) if txt else {}

        sanitized = redact_metadata(structured or {})
        encoded = json.dumps(sanitized, default=str).encode("utf-8")
        if len(encoded) > self.max_output_bytes:
            raise MCPToolError(f"MCP response exceeded {self.max_output_bytes} byte limit")

        record_audit_event(
            db,
            worker_id=ctx.worker.id,
            actor_type="mcp",
            event_type="mcp_tool_invoked",
            resource_type="mcp_tool",
            resource_id=tool_name,
            event_metadata={"status": "ok", "token_mode": ctx.token_mode},
        )
        db.commit()
        return sanitized
