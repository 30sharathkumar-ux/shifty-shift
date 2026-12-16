"""Schemas for Phase 20 Adaptive Savings and Financial Runway."""

from datetime import date
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode, NonNegativeMoney


class SavingsRunwayPlanRequest(BaseModel):
    currency: CurrencyCode = "INR"
    reserve_override: NonNegativeMoney | None = None
    daily_essentials_override: NonNegativeMoney | None = None
    target_runway_days: int = Field(default=14, ge=1, le=180)
    horizon_days: int = Field(default=30, ge=7, le=90)
    hypothetical_income_drop_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100.00"))


class UnpaidObligationSummary(BaseModel):
    id: uuid.UUID
    title: str
    amount: Decimal
    due_date: date
    is_essential: bool
    status: str


class AdaptiveContributionRange(BaseModel):
    low_earnings_week: Decimal
    typical_week: Decimal
    target_gap_amount: Decimal
    estimated_weeks_to_target: Decimal | None = None
    note: str


class SavingsRunwayOut(BaseModel):
    worker_id: uuid.UUID
    currency: str
    as_of_date: date
    runway_status: str  # estimated, unknown_denominator
    available_reserve_total: Decimal
    reserve_target_total: Decimal
    daily_essential_outflow: Decimal | None = None
    denominator_source: str  # user_corrected, recorded_essentials_30d, unknown
    estimated_runway_days: Decimal | None = None
    target_runway_days: int
    target_reserve_needed: Decimal | None = None
    unpaid_obligations_total: Decimal
    unpaid_obligations: list[UnpaidObligationSummary] = Field(default_factory=list)
    adaptive_plan: AdaptiveContributionRange
    missing_data_flags: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    transfers_executed: bool = False
    automatic_debits_enabled: bool = False
    disclaimer: str
