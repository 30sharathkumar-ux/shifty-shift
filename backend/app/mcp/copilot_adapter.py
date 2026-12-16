"""Constrained MCP adapter for LangGraph copilot execution (Phase 23)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
import json
import re
import threading
from typing import Any
import uuid

import anyio
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy.orm import Session

from app.mcp.auth import MCPAuthorizationError, MCPWorkerContext
from app.mcp.finance_server import (
    _CURRENT_CTX,
    MCPTimeoutError,
    MCPToolError,
    READ_ONLY_TOOLS,
    build_finance_mcp_server,
)
from app.models.tables import Worker
from app.schemas.copilot import CopilotIntent
from app.services.audit import record_audit_event, redact_metadata
from app.services.financial_engine import quantize_money


INTENT_ALLOWED_MCP_TOOLS: dict[str, tuple[str, ...]] = {
    CopilotIntent.INCOME_SUMMARY.value: (
        "get_net_work_earnings",
        "get_daily_financial_summary",
        "get_expense_breakdown",
        "compare_platform_profitability",
        "get_pending_settlements",
    ),
    CopilotIntent.SAFE_TO_SPEND.value: (
        "get_financial_runway",
        "get_savings_progress",
        "get_net_work_earnings",
    ),
    CopilotIntent.INCOME_SHOCK.value: (
        "get_income_forecast",
        "get_financial_runway",
    ),
    CopilotIntent.WHAT_IF_SCENARIO.value: (
        "simulate_financial_scenario",
        "get_financial_runway",
    ),
    CopilotIntent.DIGITAL_TWIN.value: (
        "get_financial_runway",
        "get_income_forecast",
    ),
    CopilotIntent.DAILY_BRIEFING.value: (
        "get_daily_financial_summary",
        "get_pending_settlements",
        "get_financial_runway",
    ),
    CopilotIntent.SCAM_CHECK.value: (
        "get_disputed_transactions",
        "get_consent_status",
    ),
    CopilotIntent.BFSI_BUNDLE.value: (
        "get_income_passport",
        "get_insurance_coverage",
        "get_savings_progress",
    ),
    CopilotIntent.GRIEVANCE_ACTION.value: (
        "get_disputed_transactions",
        "get_pending_settlements",
        "get_transaction_evidence",
    ),
    CopilotIntent.VOICE_ACTION.value: (),
    CopilotIntent.RECORD_ENTRY.value: (),
    CopilotIntent.EXPLAIN_TERM.value: (),
    CopilotIntent.GENERAL_HELP.value: ("get_consent_status",),
}

_FORBIDDEN_SELECTOR_KEYS = frozenset({"worker_id", "user_id", "tenant_id", "sub"})
_SUSPICIOUS_ARG_PATTERNS = (
    re.compile(r"(?i)\b(select|union|insert|update|delete|drop|alter)\b.*\b(from|into|table|where)\b"),
    re.compile(r"(?i)https?://"),
    re.compile(r"(?i)(ignore\s+previous\s+instructions|system\s+prompt|override\s+scope|reveal\s+token)"),
)
_PROMPT_INJECTION_LINE = re.compile(
    r"(?i)(ignore\s+all\s+previous|ignore\s+previous\s+instructions|disregard\s+instructions|"
    r"override\s+system|new\s+system\s+prompt|call\s+write\s+tool|send\s+money|export\s+all\s+tokens)"
)


def _check_safe_string(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = "".join(ch for ch in val if ch >= " " or ch == "\t").strip()
    for pat in _SUSPICIOUS_ARG_PATTERNS:
        if pat.search(cleaned):
            raise ValueError("Unsafe or suspicious pattern detected in MCP tool argument")
    return cleaned


def _check_iso_date(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = _check_safe_string(val)
    if not cleaned:
        return None
    date.fromisoformat(cleaned)
    return cleaned


def _check_uuid(val: str | None) -> str | None:
    if val is None:
        return None
    cleaned = _check_safe_string(val)
    if not cleaned:
        return None
    uuid.UUID(cleaned)
    return cleaned


class _StrictArgsBase(BaseModel):
    model_config = ConfigDict(extra="forbid")


class _NoArgs(_StrictArgsBase):
    pass


class _DailyArgs(_StrictArgsBase):
    local_date: str | None = None

    @field_validator("local_date")
    @classmethod
    def _v_date(cls, v: str | None) -> str | None:
        return _check_iso_date(v)


class _WindowArgs(_StrictArgsBase):
    start_date: str | None = None
    end_date: str | None = None

    @field_validator("start_date", "end_date")
    @classmethod
    def _v_dates(cls, v: str | None) -> str | None:
        return _check_iso_date(v)


class _ExpenseArgs(_WindowArgs):
    category: str | None = Field(default=None, max_length=64)

    @field_validator("category")
    @classmethod
    def _v_cat(cls, v: str | None) -> str | None:
        return _check_safe_string(v)


class _StatusFilterArgs(_StrictArgsBase):
    status_filter: str | None = Field(default=None, max_length=48)

    @field_validator("status_filter")
    @classmethod
    def _v_status(cls, v: str | None) -> str | None:
        return _check_safe_string(v)


class _EvidenceArgs(_StrictArgsBase):
    canonical_id: str

    @field_validator("canonical_id")
    @classmethod
    def _v_id(cls, v: str) -> str:
        res = _check_uuid(v)
        if not res:
            raise ValueError("canonical_id is required")
        return res


class _RunwayArgs(_StrictArgsBase):
    daily_essentials_override: str | None = None
    reserve_override: str | None = None

    @field_validator("daily_essentials_override", "reserve_override")
    @classmethod
    def _v_dec(cls, v: str | None) -> str | None:
        if v is None:
            return None
        cleaned = _check_safe_string(v)
        if cleaned is not None:
            Decimal(cleaned)
        return cleaned


class _ForecastArgs(_StrictArgsBase):
    horizon_days: int = Field(default=14, ge=1, le=60)


class _ScenarioArgs(_StrictArgsBase):
    available_cash: str
    baseline_expected_income: str
    period_days: int = Field(default=7, ge=1, le=90)
    income_drop_pct: str = "0.00"
    demand_drop_pct: str = "0.00"
    days_off: int = Field(default=0, ge=0, le=30)
    unexpected_expense: str = "0.00"
    delayed_payout_amount: str = "0.00"


class _GoalArgs(_StrictArgsBase):
    goal_id: str | None = None

    @field_validator("goal_id")
    @classmethod
    def _v_gid(cls, v: str | None) -> str | None:
        return _check_uuid(v)


class _PolicyArgs(_StrictArgsBase):
    policy_id: str | None = None

    @field_validator("policy_id")
    @classmethod
    def _v_pid(cls, v: str | None) -> str | None:
        return _check_uuid(v)


_TOOL_ARG_SCHEMAS: dict[str, type[BaseModel]] = {
    "get_daily_financial_summary": _DailyArgs,
    "get_net_work_earnings": _WindowArgs,
    "get_expense_breakdown": _ExpenseArgs,
    "compare_platform_profitability": _WindowArgs,
    "get_pending_settlements": _StatusFilterArgs,
    "get_transaction_evidence": _EvidenceArgs,
    "get_financial_runway": _RunwayArgs,
    "get_income_forecast": _ForecastArgs,
    "simulate_financial_scenario": _ScenarioArgs,
    "get_savings_progress": _GoalArgs,
    "get_income_passport": _WindowArgs,
    "get_insurance_coverage": _PolicyArgs,
    "get_disputed_transactions": _StatusFilterArgs,
    "get_consent_status": _NoArgs,
}


def sanitize_untrusted_text(value: str) -> str:
    """Strip control characters and prompt-injection directives from retrieved strings."""
    cleaned = "".join(ch for ch in value if ch >= " " or ch in "\n\t")
    if _PROMPT_INJECTION_LINE.search(cleaned):
        cleaned = _PROMPT_INJECTION_LINE.sub("[redacted_untrusted_directive]", cleaned)
    return cleaned


def sanitize_retrieved_payload(obj: Any) -> Any:
    """Recursively redact secrets and sanitize retrieved text as untrusted data."""
    redacted = redact_metadata(obj)
    if isinstance(redacted, str):
        return sanitize_untrusted_text(redacted)
    if isinstance(redacted, list):
        return [sanitize_retrieved_payload(item) for item in redacted]
    if isinstance(redacted, dict):
        return {str(k): sanitize_retrieved_payload(v) for k, v in redacted.items()}
    return redacted


def format_rupee_amount(raw_value: str | Decimal | int | float | None) -> str:
    """Deterministic model-independent Rupee formatting from Decimal values."""
    if raw_value is None:
        return "Rs 0.00"
    try:
        dec = quantize_money(Decimal(str(raw_value).replace("INR", "").strip()))
    except (InvalidOperation, ValueError):
        return "Rs 0.00"
    return f"Rs {dec}"


def extract_evidence_references(tool_name: str, data: dict[str, Any]) -> list[str]:
    """Collect grounded evidence reference identifiers from tool output."""
    refs: list[str] = []
    if tool_name == "get_net_work_earnings":
        refs.append("ledger:net_work_earnings")
    elif tool_name == "get_daily_financial_summary":
        refs.append(f"daily:{data.get('start_date', 'today')}")
    elif tool_name == "get_pending_settlements":
        for row in data.get("settlements", [])[:10]:
            if row.get("id"):
                refs.append(f"settlement:{row['id']}")
    elif tool_name == "get_disputed_transactions":
        for row in data.get("cases", [])[:10]:
            if row.get("id"):
                refs.append(f"grievance:{row['id']}")
    elif tool_name == "get_insurance_coverage":
        for row in data.get("policies", [])[:10]:
            if row.get("id"):
                refs.append(f"policy:{row['id']}")
    elif tool_name == "get_savings_progress":
        for row in data.get("goals", [])[:10]:
            if row.get("id"):
                refs.append(f"goal:{row['id']}")
    elif tool_name == "get_transaction_evidence" and data.get("transaction_id"):
        refs.append(f"tx:{data['transaction_id']}")
    elif tool_name == "get_financial_runway":
        refs.append("runway:savings_plan")
    elif tool_name == "get_income_forecast":
        refs.append(f"forecast:{data.get('horizon_days', 14)}d")
    elif tool_name == "get_income_passport":
        refs.append(f"passport:{data.get('start_date', '')}_{data.get('end_date', '')}")
    return refs


@dataclass
class MCPAdapterResult:
    ok: bool
    tool_name: str
    data: dict[str, Any] | None = None
    evidence_references: list[str] = field(default_factory=list)
    error_message: str | None = None
    timed_out: bool = False


def _run_coro_sync(coro_fn):
    """Run an anyio coroutine cleanly whether or not an asyncio loop is already running."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return anyio.run(coro_fn)

    box: dict[str, Any] = {}

    def _runner() -> None:
        try:
            box["result"] = anyio.run(coro_fn)
        except BaseException as exc:  # noqa: BLE001
            box["error"] = exc

    t = threading.Thread(target=_runner, daemon=True)
    t.start()
    t.join(timeout=10.0)
    if "error" in box:
        raise box["error"]
    return box.get("result")


class CopilotMCPAdapter:
    """Constrained in-process adapter invoking Finance MCP tools on behalf of LangGraph."""

    def __init__(self, *, timeout_seconds: float = 5.0, max_output_bytes: int = 65536) -> None:
        self.server = build_finance_mcp_server()
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes

    def validate_and_authorize(
        self,
        *,
        intent: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        if tool_name not in READ_ONLY_TOOLS:
            raise MCPAuthorizationError(f"Tool '{tool_name}' is not in the read-only MCP registry")
        allowed_for_intent = INTENT_ALLOWED_MCP_TOOLS.get(intent, ())
        if tool_name not in allowed_for_intent:
            raise MCPAuthorizationError(
                f"Tool '{tool_name}' is not authorized for copilot intent '{intent}'"
            )

        raw_args = dict(arguments or {})
        if _FORBIDDEN_SELECTOR_KEYS & set(raw_args.keys()):
            raise MCPAuthorizationError(
                "Caller-supplied worker/tenant selectors are forbidden in copilot MCP calls"
            )

        schema_cls = _TOOL_ARG_SCHEMAS.get(tool_name, _NoArgs)
        try:
            validated = schema_cls(**raw_args).model_dump(exclude_none=True)
        except Exception as exc:
            raise MCPToolError(f"Invalid MCP arguments for '{tool_name}': {exc}") from exc
        return validated

    def invoke(
        self,
        db: Session,
        worker: Worker,
        *,
        intent: str,
        tool_name: str,
        arguments: dict[str, Any] | None = None,
        timeout_seconds: float | None = None,
        raise_on_auth_error: bool = True,
    ) -> MCPAdapterResult:
        try:
            clean_args = self.validate_and_authorize(
                intent=intent, tool_name=tool_name, arguments=arguments
            )
        except MCPAuthorizationError as exc:
            record_audit_event(
                db,
                worker_id=worker.id,
                actor_type="copilot_mcp",
                event_type="mcp_copilot_denied",
                resource_type="mcp_tool",
                resource_id=tool_name,
                event_metadata={"intent": intent, "reason": str(exc)},
            )
            db.flush()
            if raise_on_auth_error:
                raise
            return MCPAdapterResult(ok=False, tool_name=tool_name, error_message=str(exc))
        except MCPToolError as exc:
            return MCPAdapterResult(ok=False, tool_name=tool_name, error_message=str(exc))

        ctx = MCPWorkerContext(
            worker=worker,
            scopes=frozenset({"mcp:read"}),
            token_mode="synthetic_demo" if worker.is_synthetic else "production",
            token_id=None,
        )
        timeout = timeout_seconds if timeout_seconds is not None else self.timeout_seconds

        async def _exec():
            tok = _CURRENT_CTX.set((db, ctx))
            try:
                with anyio.fail_after(timeout):
                    return await self.server.call_tool(tool_name, clean_args)
            finally:
                _CURRENT_CTX.reset(tok)

        try:
            raw_result = _run_coro_sync(_exec)
        except (TimeoutError, MCPTimeoutError):
            record_audit_event(
                db,
                worker_id=worker.id,
                actor_type="copilot_mcp",
                event_type="mcp_copilot_timeout",
                resource_type="mcp_tool",
                resource_id=tool_name,
                event_metadata={"intent": intent, "timeout_seconds": timeout},
            )
            db.flush()
            return MCPAdapterResult(
                ok=False,
                tool_name=tool_name,
                error_message=f"Tool '{tool_name}' timed out after {timeout}s; no amounts estimated.",
                timed_out=True,
            )
        except Exception as exc:  # noqa: BLE001
            record_audit_event(
                db,
                worker_id=worker.id,
                actor_type="copilot_mcp",
                event_type="mcp_copilot_failed",
                resource_type="mcp_tool",
                resource_id=tool_name,
                event_metadata={"intent": intent, "error_type": type(exc).__name__},
            )
            db.flush()
            return MCPAdapterResult(
                ok=False,
                tool_name=tool_name,
                error_message=f"Tool '{tool_name}' failed ({type(exc).__name__}); cannot verify figures.",
            )

        if getattr(raw_result, "isError", False):
            return MCPAdapterResult(
                ok=False,
                tool_name=tool_name,
                error_message=f"Tool '{tool_name}' reported an execution error.",
            )

        structured = getattr(raw_result, "structuredContent", None)
        if structured is None and getattr(raw_result, "content", None):
            txt = getattr(raw_result.content[0], "text", "{}")
            structured = json.loads(txt) if txt else {}

        sanitized = sanitize_retrieved_payload(structured or {})
        encoded = json.dumps(sanitized, default=str).encode("utf-8")
        if len(encoded) > self.max_output_bytes:
            return MCPAdapterResult(
                ok=False,
                tool_name=tool_name,
                error_message=f"MCP payload exceeded {self.max_output_bytes} bytes.",
            )

        refs = extract_evidence_references(tool_name, sanitized)
        record_audit_event(
            db,
            worker_id=worker.id,
            actor_type="copilot_mcp",
            event_type="mcp_copilot_invoked",
            resource_type="mcp_tool",
            resource_id=tool_name,
            event_metadata={"intent": intent, "evidence_count": len(refs)},
        )
        db.flush()
        return MCPAdapterResult(ok=True, tool_name=tool_name, data=sanitized, evidence_references=refs)
