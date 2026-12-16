"""Schemas for Phase 15 Income and Expense Forecasting with Backtesting."""

from datetime import date, datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CurrencyCode


class ForecastRequest(BaseModel):
    horizon_days: int = Field(default=14, ge=1, le=60)
    currency: CurrencyCode = "INR"
    as_of_date: date | None = None


class ForecastBand(BaseModel):
    daily_low: Decimal
    daily_expected: Decimal
    daily_high: Decimal
    horizon_low: Decimal
    horizon_expected: Decimal
    horizon_high: Decimal


class ForecastModelMetric(BaseModel):
    model_name: str
    mae: Decimal
    mape_pct: Decimal | None = None
    interval_coverage_pct: Decimal
    eval_points: int
    selected: bool = False


class ForecastDayEstimate(BaseModel):
    date: date
    weekday: str
    income_low: Decimal
    income_expected: Decimal
    income_high: Decimal
    work_expense_low: Decimal
    work_expense_expected: Decimal
    work_expense_high: Decimal
    pending_settlement_inflow: Decimal = Decimal("0.00")
    scheduled_obligation_outflow: Decimal = Decimal("0.00")


class ForecastResponse(BaseModel):
    run_id: uuid.UUID | None = None
    worker_id: uuid.UUID
    mode: str  # synthetic, live_ledger
    status: str  # ready, sparse_fallback, disabled_inadequate_quality
    horizon_days: int
    currency: str
    as_of_date: date
    model_name: str
    model_version: str
    data_snapshot_hash: str
    sample_active_days: int
    sample_calendar_days: int
    missing_days_count: int
    irregular_schedule: bool
    income_band: ForecastBand
    work_expense_band: ForecastBand
    pending_settlements_total: Decimal = Decimal("0.00")
    scheduled_obligations_total: Decimal = Decimal("0.00")
    model_disabled_reason: str | None = None
    baseline_comparisons: list[ForecastModelMetric] = Field(default_factory=list)
    daily_breakdown: list[ForecastDayEstimate] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    disclaimer: str
    created_at: datetime | None = None


class ForecastRunSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    horizon_days: int
    currency: str
    as_of_date: date
    model_name: str
    model_version: str
    data_snapshot_hash: str
    status: str
    sample_active_days: int
    sample_calendar_days: int
    created_at: datetime


class ForecastOverviewResponse(BaseModel):
    preview: ForecastResponse
    recent_runs: list[ForecastRunSummary] = Field(default_factory=list)
