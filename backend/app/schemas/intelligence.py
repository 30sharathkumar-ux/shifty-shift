"""Schemas for Income Shock Radar and What-If Financial Simulator (Phase 3)."""

from datetime import date, datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CurrencyCode, DataProvenance, NonNegativeMoney


class IncomeShockAnalyzeRequest(BaseModel):
    as_of_date: date | None = None
    recent_days: int = Field(default=7, ge=3, le=30)
    baseline_days: int = Field(default=21, ge=7, le=90)
    drop_threshold_pct: Decimal | None = Field(default=None, gt=Decimal("0.00"), le=Decimal("95.00"))
    min_baseline_active_days: int = Field(default=5, ge=2, le=30)
    min_recent_active_days: int = Field(default=3, ge=1, le=14)
    obligation_horizon_days: int | None = Field(default=None, ge=1, le=60)
    currency: CurrencyCode = "INR"
    persist_alert: bool = True


class AffectedObligationSummary(BaseModel):
    id: uuid.UUID
    title: str
    category: str
    amount: Decimal
    due_date: date
    is_essential: bool


class IncomeShockAnalysisOut(BaseModel):
    worker_id: uuid.UUID
    currency: str
    status: str  # alert_triggered, stable, insufficient_data
    data_sufficient: bool
    alert_triggered: bool
    severity: str | None = None  # medium, high
    baseline_period: str
    comparison_period: str
    baseline_active_days: int
    recent_active_days: int
    baseline_total: Decimal
    recent_total: Decimal
    baseline_daily_avg: Decimal | None = None
    recent_daily_avg: Decimal | None = None
    percentage_change: Decimal | None = None
    drop_threshold_pct: Decimal
    affected_obligations: list[AffectedObligationSummary] = Field(default_factory=list)
    upcoming_essential_total: Decimal = Decimal("0.00")
    explanation: str
    weekly_pattern_note: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    alert_id: uuid.UUID | None = None
    alert_status: str | None = None
    is_synthetic_profile: bool = False
    protection_status: str = "unassessed"


class FinancialAlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    alert_type: str
    severity: str
    baseline_period: str
    comparison_period: str
    baseline_value: Decimal
    recent_value: Decimal
    percentage_change: Decimal
    evidence_json: dict
    explanation: str
    status: str
    created_at: datetime


class WhatIfScenarioRequest(BaseModel):
    scenario_type: str = Field(default="custom", max_length=48)
    available_cash: NonNegativeMoney
    available_cash_provenance: DataProvenance = DataProvenance.MANUAL
    baseline_expected_income: NonNegativeMoney
    baseline_income_provenance: DataProvenance = DataProvenance.ESTIMATED
    period_days: int = Field(default=7, ge=1, le=90)
    currency: CurrencyCode = "INR"
    income_drop_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100.00"))
    demand_drop_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100.00"))
    income_drop_amount: NonNegativeMoney = Decimal("0.00")
    days_off: int = Field(default=0, ge=0, le=90)
    unexpected_expense: NonNegativeMoney = Decimal("0.00")
    new_recurring_expense: NonNegativeMoney = Decimal("0.00")
    delayed_payout_amount: NonNegativeMoney = Decimal("0.00")
    pending_settlements_amount: NonNegativeMoney = Decimal("0.00")
    protection_reserve_available: NonNegativeMoney = Decimal("0.00")
    chosen_reserve_override: NonNegativeMoney | None = None
    persist_run: bool = True


class ScenarioInputLabel(BaseModel):
    name: str
    value: str
    provenance: str  # actual, user_entered, imported, estimated, hypothetical


class ScenarioComparisonOut(BaseModel):
    run_id: uuid.UUID | None = None
    worker_id: uuid.UUID
    scenario_type: str
    currency: str
    period_days: int
    baseline_expected_income: Decimal
    scenario_income: Decimal
    known_essential_expenses: Decimal
    additional_scenario_expenses: Decimal
    chosen_reserve: Decimal
    baseline_projected_discretionary: Decimal
    baseline_shortfall: Decimal
    baseline_is_shortfall: bool
    scenario_projected_discretionary: Decimal
    scenario_shortfall: Decimal
    scenario_is_shortfall: bool
    net_impact_delta: Decimal
    formula_explanation: str
    pending_settlements_amount: Decimal = Decimal("0.00")
    protection_status: str = "unassessed"
    is_hypothetical: bool = True
    input_labels: list[ScenarioInputLabel] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    created_at: datetime | None = None


class ScenarioRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    scenario_type: str
    input_json: dict
    result_json: dict
    assumptions_json: dict
    created_at: datetime


class DigitalTwinRequest(BaseModel):
    opening_available_cash: NonNegativeMoney = Decimal("4500.00")
    horizon_days: int = Field(default=30, ge=7, le=60)
    currency: CurrencyCode = "INR"
    fuel_cost_change_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("-50.00"), le=Decimal("200.00"))
    demand_drop_pct: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"), le=Decimal("100.00"))
    days_off: int = Field(default=0, ge=0, le=30)
    days_off_start_day: int = Field(default=1, ge=1, le=30)
    repair_expense: NonNegativeMoney = Decimal("0.00")
    repair_day: int = Field(default=5, ge=1, le=60)
    delayed_payout_amount: NonNegativeMoney = Decimal("0.00")
    payout_delay_days: int = Field(default=0, ge=0, le=30)
    new_recurring_expense: NonNegativeMoney = Decimal("0.00")
    new_recurring_frequency: str = Field(default="weekly")  # weekly, monthly
    include_pending_settlements: bool = True
    assumed_daily_income_override: NonNegativeMoney | None = None
    assumed_daily_work_cost_override: NonNegativeMoney | None = None


class DigitalTwinIncomeForecast(BaseModel):
    method: str  # exponential_smoothing, user_override, insufficient_history_fallback
    daily_low: Decimal
    daily_expected: Decimal
    daily_high: Decimal
    daily_work_cost_baseline: Decimal
    backtest_mape_pct: Decimal | None = None
    uncertainty_note: str


class DigitalTwinDayPoint(BaseModel):
    day_index: int
    date: date
    label: str
    is_day_off: bool = False
    projected_inflow: Decimal
    pending_settlement_inflow: Decimal = Decimal("0.00")
    projected_work_cost: Decimal
    obligation_outflow: Decimal
    extra_scenario_outflow: Decimal
    closing_low: Decimal
    closing_expected: Decimal
    closing_high: Decimal
    events: list[str] = Field(default_factory=list)


class DigitalTwinResponse(BaseModel):
    worker_id: uuid.UUID
    currency: str
    horizon_days: int
    opening_available_cash: Decimal
    income_forecast: DigitalTwinIncomeForecast
    ending_expected_balance: Decimal
    ending_low_balance: Decimal
    ending_high_balance: Decimal
    lowest_expected_balance: Decimal
    lowest_balance_date: date
    first_shortfall_date: date | None = None
    total_projected_inflows: Decimal
    total_projected_work_costs: Decimal
    total_projected_net_earnings: Decimal = Decimal("0.00")
    total_pending_settlements: Decimal = Decimal("0.00")
    total_scheduled_obligations: Decimal
    total_extra_scenario_costs: Decimal
    is_hypothetical: bool = True
    protection_status: str = "unassessed"
    protection_summary: str = ""
    forecast_model_name: str | None = None
    forecast_status: str | None = None
    timeline: list[DigitalTwinDayPoint] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class ProactiveInsight(BaseModel):
    code: str
    severity: str  # high, medium, info
    title: str
    message: str
    metric_value: str | None = None


class DailyBriefingResponse(BaseModel):
    worker_id: uuid.UUID
    worker_name: str
    generated_at: datetime
    currency: str
    headline: str
    recent_7d_net_earnings: Decimal
    recent_7d_fuel_spend: Decimal
    upcoming_14d_obligations: Decimal
    reserve_progress_pct: Decimal
    reserve_current_total: Decimal
    reserve_target_total: Decimal
    insights: list[ProactiveInsight] = Field(default_factory=list)
    scheduler_status: str
    assumptions: list[str] = Field(default_factory=list)
    is_synthetic_profile: bool = False
