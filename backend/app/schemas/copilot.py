"""Typed schemas for LangGraph financial copilot, confirmation workflow, and voice endpoints."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode, ExpenseType, NonNegativeMoney, PositiveMoney
from app.schemas.financial_summary import NetEarningsSummary


class CopilotIntent(str, Enum):
    INCOME_SUMMARY = "income_summary"
    SAFE_TO_SPEND = "safe_to_spend"
    INCOME_SHOCK = "income_shock"
    WHAT_IF_SCENARIO = "what_if_scenario"
    DIGITAL_TWIN = "digital_twin"
    DAILY_BRIEFING = "daily_briefing"
    SCAM_CHECK = "scam_check"
    BFSI_BUNDLE = "bfsi_bundle"
    GRIEVANCE_ACTION = "grievance_action"
    VOICE_ACTION = "voice_action"
    RECORD_ENTRY = "record_entry"
    EXPLAIN_TERM = "explain_term"
    GENERAL_HELP = "general_help"


class ProposedEarningEntry(BaseModel):
    source_id: uuid.UUID | None = None
    source_name: str = Field(min_length=1, max_length=120)
    gross_amount: PositiveMoney
    incentive_amount: NonNegativeMoney = Decimal("0.00")
    tip_amount: NonNegativeMoney = Decimal("0.00")
    deduction_amount: NonNegativeMoney = Decimal("0.00")
    currency: CurrencyCode = "INR"
    earned_at: datetime
    notes: str | None = None
    is_ambiguous: bool = False
    ambiguity_reason: str | None = None


class ProposedExpenseEntry(BaseModel):
    category: str = Field(min_length=1, max_length=64)
    amount: PositiveMoney
    expense_type: ExpenseType
    currency: CurrencyCode = "INR"
    spent_at: datetime
    description: str | None = None
    is_ambiguous: bool = False
    ambiguity_reason: str | None = None


class ToolExecutionTrace(BaseModel):
    tool_name: str
    arguments: dict = Field(default_factory=dict)
    summary: str


class CopilotQueryRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    language: str | None = Field(default=None, min_length=2, max_length=32)
    available_cash: NonNegativeMoney | None = None
    expected_income: NonNegativeMoney | None = None


class CopilotQueryResponse(BaseModel):
    intent: CopilotIntent
    detected_language: str
    reply_text: str
    requires_confirmation: bool = False
    proposed_earnings: list[ProposedEarningEntry] = Field(default_factory=list)
    proposed_expenses: list[ProposedExpenseEntry] = Field(default_factory=list)
    tool_traces: list[ToolExecutionTrace] = Field(default_factory=list)
    supporting_figures: dict[str, str] = Field(default_factory=dict)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    llm_provider_used: str = "deterministic_fallback"
    data_provenance_notes: list[str] = Field(default_factory=list)
    ui_action: dict | None = None
    evidence_references: list[str] = Field(default_factory=list)
    clarification_needed: bool = False


class CopilotConfirmEntriesRequest(BaseModel):
    confirmed: bool = False
    earnings: list[ProposedEarningEntry] = Field(default_factory=list)
    expenses: list[ProposedExpenseEntry] = Field(default_factory=list)


class CopilotConfirmEntriesResponse(BaseModel):
    saved_earning_ids: list[uuid.UUID] = Field(default_factory=list)
    saved_expense_ids: list[uuid.UUID] = Field(default_factory=list)
    summary_after_save: NetEarningsSummary | None = None


class VoiceTextUtteranceRequest(BaseModel):
    transcript_text: str = Field(min_length=1, max_length=2000)
    language_hint: str | None = Field(default=None, min_length=2, max_length=32)
    available_cash: NonNegativeMoney | None = None
    expected_income: NonNegativeMoney | None = None


class VoiceUtteranceResponse(BaseModel):
    transcript_text: str
    detected_language: str
    stt_provider_mode: str
    tts_provider_mode: str
    tts_audio_base64: str | None = None
    copilot_response: CopilotQueryResponse
