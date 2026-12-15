"""Deterministic net-earnings, cash-flow, and safe-to-spend schemas."""

from datetime import date, datetime
from decimal import Decimal
import uuid
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode, DataProvenance, NonNegativeMoney


class SourceEarningsBreakdown(BaseModel):
    source_id: uuid.UUID
    source_name: str
    work_category: str
    gross_amount: Decimal
    incentive_amount: Decimal
    tip_amount: Decimal
    gross_recorded_income: Decimal
    deduction_amount: Decimal
    record_count: int
    provenance_counts: dict[str, int]
    verification_counts: dict[str, int]


class ExpenseCategoryBreakdown(BaseModel):
    category: str
    expense_type: str
    total_amount: Decimal
    record_count: int


class NetEarningsSummary(BaseModel):
    worker_id: uuid.UUID
    currency: str
    period_start: datetime | None = None
    period_end: datetime | None = None
    gross_earnings: Decimal
    total_incentives: Decimal
    total_tips: Decimal
    gross_recorded_income: Decimal
    platform_deductions: Decimal
    recorded_work_expenses: Decimal
    net_work_earnings: Decimal
    net_earnings_label: str = "Net of recorded work costs (not guaranteed total take-home income)"
    recorded_household_expenses: Decimal
    recorded_financial_obligations_paid: Decimal
    recorded_other_expenses: Decimal
    upcoming_essential_obligations: Decimal
    reserve_target_total: Decimal
    source_breakdown: list[SourceEarningsBreakdown] = Field(default_factory=list)
    expense_breakdown: list[ExpenseCategoryBreakdown] = Field(default_factory=list)
    formula_explanation: str
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    is_synthetic_profile: bool = False


class CashFlowLineItem(BaseModel):
    label: str
    amount: Decimal
    item_type: str  # opening_funds, expected_inflow, expected_outflow, reserve
    provenance: str
    included: bool = True
    note: str | None = None


class CashFlowEstimate(BaseModel):
    worker_id: uuid.UUID
    currency: str
    period_start: date
    period_end: date
    period_days: int
    opening_available_funds: Decimal
    expected_inflows: Decimal
    expected_outflows: Decimal
    estimated_closing_funds: Decimal
    inflow_provenance: str
    formula_explanation: str
    included_items: list[CashFlowLineItem] = Field(default_factory=list)
    excluded_items: list[CashFlowLineItem] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class SafeToSpendRequest(BaseModel):
    available_funds: NonNegativeMoney
    available_funds_provenance: DataProvenance = DataProvenance.MANUAL
    expected_income: NonNegativeMoney = Decimal("0.00")
    expected_income_provenance: DataProvenance = DataProvenance.ESTIMATED
    chosen_reserve: NonNegativeMoney | None = None
    period_days: int = Field(default=7, ge=1, le=90)
    currency: CurrencyCode = "INR"


class SafeToSpendResponse(BaseModel):
    worker_id: uuid.UUID
    currency: str
    period_start: date
    period_end: date
    period_days: int
    available_funds: Decimal
    available_funds_provenance: str
    expected_income: Decimal
    expected_income_provenance: str
    known_essential_expenses: Decimal
    chosen_reserve: Decimal
    estimated_safe_to_spend: Decimal
    estimated_shortfall: Decimal
    is_shortfall: bool
    safe_to_spend_label: str = (
        "Budgeting estimate based on entered data (not guaranteed safe spending)"
    )
    formula_explanation: str
    included_items: list[CashFlowLineItem] = Field(default_factory=list)
    excluded_items: list[CashFlowLineItem] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    is_synthetic_profile: bool = False


class FinancialTrendPoint(BaseModel):
    date: date
    label: str
    gross_recorded_income: Decimal
    platform_deductions: Decimal
    work_expenses: Decimal
    household_expenses: Decimal
    net_work_earnings: Decimal


class FinancialTrendsResponse(BaseModel):
    worker_id: uuid.UUID
    currency: str
    days: int
    points: list[FinancialTrendPoint] = Field(default_factory=list)
    formula_note: str = "Daily net work earnings = gross recorded income - platform deductions - recorded work expenses"
    warnings: list[str] = Field(default_factory=list)


class SummaryExportResponse(BaseModel):
    worker_id: uuid.UUID
    worker_name: str
    generated_at: datetime
    currency: str
    is_synthetic_profile: bool
    plain_text_report: str
    csv_report: str
    summary: NetEarningsSummary



ActivityMetric = Literal[
    "earned_income", "received_cash", "work_costs", "net_work_earnings",
    "personal_spending", "remaining_recorded_cash",
]


class ActivityValue(BaseModel):
    amount: Decimal | None
    coverage: Literal["recorded_only", "unknown"]


class RecordedActivity(BaseModel):
    start_date: date
    end_date: date
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    currency: str
    earned_income: ActivityValue
    received_cash: ActivityValue
    work_costs: ActivityValue
    net_work_earnings: ActivityValue
    personal_spending: ActivityValue
    remaining_recorded_cash: ActivityValue
    base_earnings: Decimal | None
    incentives: Decimal | None
    tips: Decimal | None
    recorded_platform_deductions: Decimal | None
    recorded_work_expenses: Decimal | None
    cash_adjustments: Decimal | None
    missing_inputs: list[Literal["earned_income", "receipts", "work_expenses",
                                 "personal_expenses", "cash_inflows", "cash_outflows"]]


class ActivityEntry(BaseModel):
    transaction_id: uuid.UUID
    date: date
    economic_type: str
    category: str | None
    contribution: Decimal
