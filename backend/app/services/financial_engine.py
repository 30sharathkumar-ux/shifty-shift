"""Deterministic financial calculation engine (Section 13 of blueprint).

All financial arithmetic uses Decimal (never float) and explicit currency checks.
"""

from collections import defaultdict
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
import uuid

from app.schemas.financial_summary import (
    ActivityValue,
    RecordedActivity,
    CashFlowEstimate,
    CashFlowLineItem,
    ExpenseCategoryBreakdown,
    FinancialTrendPoint,
    FinancialTrendsResponse,
    NetEarningsSummary,
    SafeToSpendResponse,
    SourceEarningsBreakdown,
)


TWO_DP = Decimal("0.01")


class FinancialCalculationError(ValueError):
    """Raised when financial inputs violate consistency or validation rules."""


@dataclass(frozen=True)
class EarningRecordInput:
    source_id: uuid.UUID
    source_name: str
    work_category: str
    gross_amount: Decimal
    incentive_amount: Decimal
    tip_amount: Decimal
    deduction_amount: Decimal
    currency: str
    verification_status: str
    data_provenance: str


@dataclass(frozen=True)
class ExpenseRecordInput:
    category: str
    amount: Decimal
    currency: str
    expense_type: str


@dataclass(frozen=True)
class ObligationInput:
    amount: Decimal
    currency: str
    is_essential: bool
    status: str


@dataclass(frozen=True)
class ReserveInput:
    target_amount: Decimal
    currency: str
    goal_name: str = "Emergency reserve"


@dataclass(frozen=True)
class DetailedObligationInput:
    title: str
    category: str
    amount: Decimal
    currency: str
    due_date: date
    is_essential: bool
    status: str


def quantize_money(value: Decimal) -> Decimal:
    """Round money only at presentation/summary boundary using standard half-up."""
    return value.quantize(TWO_DP, rounding=ROUND_HALF_UP)


def _validate_non_negative(value: Decimal, field_name: str) -> Decimal:
    if value < Decimal("0.00"):
        raise FinancialCalculationError(f"{field_name} cannot be negative (got {value})")
    return value


def _check_currency(record_currency: str, expected_currency: str) -> str:
    normalized = record_currency.strip().upper()
    if normalized != expected_currency:
        raise FinancialCalculationError(
            f"Currency mismatch: expected {expected_currency}, found {normalized}"
        )
    return normalized


def calculate_net_earnings_summary(
    *,
    worker_id: uuid.UUID,
    earnings: list[EarningRecordInput],
    expenses: list[ExpenseRecordInput],
    obligations: list[ObligationInput] | None = None,
    reserves: list[ReserveInput] | None = None,
    currency: str = "INR",
    period_start: datetime | None = None,
    period_end: datetime | None = None,
    is_synthetic_profile: bool = False,
) -> NetEarningsSummary:
    """Compute deterministic gross-to-net work earnings and expense separation."""
    expected_currency = currency.strip().upper()
    obligations = obligations or []
    reserves = reserves or []

    gross_earnings = Decimal("0.00")
    total_incentives = Decimal("0.00")
    total_tips = Decimal("0.00")
    platform_deductions = Decimal("0.00")

    source_buckets: dict[uuid.UUID, dict] = {}
    provenance_seen: set[str] = set()

    for item in earnings:
        _check_currency(item.currency, expected_currency)
        gross = _validate_non_negative(Decimal(item.gross_amount), "gross_amount")
        incentive = _validate_non_negative(Decimal(item.incentive_amount), "incentive_amount")
        tip = _validate_non_negative(Decimal(item.tip_amount), "tip_amount")
        deduction = _validate_non_negative(Decimal(item.deduction_amount), "deduction_amount")

        gross_earnings += gross
        total_incentives += incentive
        total_tips += tip
        platform_deductions += deduction
        provenance_seen.add(item.data_provenance)

        if item.source_id not in source_buckets:
            source_buckets[item.source_id] = {
                "source_id": item.source_id,
                "source_name": item.source_name,
                "work_category": item.work_category,
                "gross_amount": Decimal("0.00"),
                "incentive_amount": Decimal("0.00"),
                "tip_amount": Decimal("0.00"),
                "deduction_amount": Decimal("0.00"),
                "record_count": 0,
                "provenance_counts": defaultdict(int),
                "verification_counts": defaultdict(int),
            }
        bucket = source_buckets[item.source_id]
        bucket["gross_amount"] += gross
        bucket["incentive_amount"] += incentive
        bucket["tip_amount"] += tip
        bucket["deduction_amount"] += deduction
        bucket["record_count"] += 1
        bucket["provenance_counts"][item.data_provenance] += 1
        bucket["verification_counts"][item.verification_status] += 1

    gross_recorded_income = gross_earnings + total_incentives + total_tips

    recorded_work_expenses = Decimal("0.00")
    recorded_household_expenses = Decimal("0.00")
    recorded_financial_obligations_paid = Decimal("0.00")
    recorded_other_expenses = Decimal("0.00")
    expense_buckets: dict[tuple[str, str], dict] = {}

    for exp in expenses:
        _check_currency(exp.currency, expected_currency)
        amount = _validate_non_negative(Decimal(exp.amount), "expense.amount")

        if exp.expense_type == "work_related":
            recorded_work_expenses += amount
        elif exp.expense_type == "household":
            recorded_household_expenses += amount
        elif exp.expense_type == "financial_obligation":
            recorded_financial_obligations_paid += amount
        else:
            recorded_other_expenses += amount

        key = (exp.category, exp.expense_type)
        if key not in expense_buckets:
            expense_buckets[key] = {
                "category": exp.category,
                "expense_type": exp.expense_type,
                "total_amount": Decimal("0.00"),
                "record_count": 0,
            }
        expense_buckets[key]["total_amount"] += amount
        expense_buckets[key]["record_count"] += 1

    net_work_earnings = gross_recorded_income - platform_deductions - recorded_work_expenses

    upcoming_essential_obligations = Decimal("0.00")
    for ob in obligations:
        _check_currency(ob.currency, expected_currency)
        ob_amount = _validate_non_negative(Decimal(ob.amount), "obligation.amount")
        if ob.is_essential and ob.status == "upcoming":
            upcoming_essential_obligations += ob_amount

    reserve_target_total = Decimal("0.00")
    for res in reserves:
        _check_currency(res.currency, expected_currency)
        res_target = _validate_non_negative(Decimal(res.target_amount), "reserve.target_amount")
        reserve_target_total += res_target

    source_breakdown = [
        SourceEarningsBreakdown(
            source_id=b["source_id"],
            source_name=b["source_name"],
            work_category=b["work_category"],
            gross_amount=quantize_money(b["gross_amount"]),
            incentive_amount=quantize_money(b["incentive_amount"]),
            tip_amount=quantize_money(b["tip_amount"]),
            gross_recorded_income=quantize_money(
                b["gross_amount"] + b["incentive_amount"] + b["tip_amount"]
            ),
            deduction_amount=quantize_money(b["deduction_amount"]),
            record_count=b["record_count"],
            provenance_counts=dict(b["provenance_counts"]),
            verification_counts=dict(b["verification_counts"]),
        )
        for b in sorted(source_buckets.values(), key=lambda x: x["source_name"].lower())
    ]

    expense_breakdown = [
        ExpenseCategoryBreakdown(
            category=b["category"],
            expense_type=b["expense_type"],
            total_amount=quantize_money(b["total_amount"]),
            record_count=b["record_count"],
        )
        for b in sorted(
            expense_buckets.values(), key=lambda x: (x["expense_type"], x["category"].lower())
        )
    ]

    assumptions = [
        "Net work earnings subtracts only platform deductions and work-related expenses recorded in ShiftShield.",
        "Household expenses and upcoming rent/EMI obligations are tracked separately from work operating costs.",
        "Ensure platform deductions already reflected in net payouts are not also entered as work expenses.",
    ]

    warnings: list[str] = []
    if not earnings:
        warnings.append("No earnings records found for the selected filter.")
    if earnings and recorded_work_expenses == Decimal("0.00"):
        warnings.append(
            "No work-related expenses were recorded; net work earnings may overstate actual take-home pay."
        )
    if "manual" in provenance_seen:
        warnings.append("Summary includes manually entered records that are self-reported, not platform-verified.")
    if is_synthetic_profile:
        warnings.append("This profile uses synthetic demo data for testing and demonstration.")

    formula_explanation = (
        f"Gross recorded income ({quantize_money(gross_recorded_income)} {expected_currency}) "
        f"- platform deductions ({quantize_money(platform_deductions)} {expected_currency}) "
        f"- recorded work expenses ({quantize_money(recorded_work_expenses)} {expected_currency}) "
        f"= {quantize_money(net_work_earnings)} {expected_currency} (net of recorded work costs)"
    )

    return NetEarningsSummary(
        worker_id=worker_id,
        currency=expected_currency,
        period_start=period_start,
        period_end=period_end,
        gross_earnings=quantize_money(gross_earnings),
        total_incentives=quantize_money(total_incentives),
        total_tips=quantize_money(total_tips),
        gross_recorded_income=quantize_money(gross_recorded_income),
        platform_deductions=quantize_money(platform_deductions),
        recorded_work_expenses=quantize_money(recorded_work_expenses),
        net_work_earnings=quantize_money(net_work_earnings),
        recorded_household_expenses=quantize_money(recorded_household_expenses),
        recorded_financial_obligations_paid=quantize_money(recorded_financial_obligations_paid),
        recorded_other_expenses=quantize_money(recorded_other_expenses),
        upcoming_essential_obligations=quantize_money(upcoming_essential_obligations),
        reserve_target_total=quantize_money(reserve_target_total),
        source_breakdown=source_breakdown,
        expense_breakdown=expense_breakdown,
        formula_explanation=formula_explanation,
        assumptions=assumptions,
        warnings=warnings,
        is_synthetic_profile=is_synthetic_profile,
    )


CASH_ADJUSTMENT_TYPES = frozenset({"refund", "reversal", "loan_proceeds", "loan_repayment"})


@dataclass(frozen=True)
class ActivityPosting:
    economic_type: str
    direction: str
    amount: Decimal
    currency: str
    expense_type: str | None
    deduction_amount: Decimal
    incentive_amount: Decimal
    tip_amount: Decimal


def activity_contributions(posting: ActivityPosting) -> dict[str, Decimal]:
    """Give each canonical event one role in each independent measure."""
    amount = posting.amount
    kind = posting.economic_type
    if kind == "earning":
        fees = posting.deduction_amount
        result = {"earned_income": amount, "net_work_earnings": amount - fees}
        if fees:
            result["work_costs"] = fees
        return result
    if kind == "payout_receipt":
        return {"received_cash": amount, "remaining_recorded_cash": amount}
    if kind == "expense":
        result = {"remaining_recorded_cash": -amount}
        if posting.expense_type == "work_related":
            result.update(work_costs=amount, net_work_earnings=-amount)
        elif posting.expense_type == "household":
            result["personal_spending"] = amount
        return result
    if kind in CASH_ADJUSTMENT_TYPES:
        return {"remaining_recorded_cash": amount if posting.direction == "credit" else -amount}
    return {}


def calculate_recorded_activity(
    postings: Iterable[ActivityPosting], *, start_date: date, end_date: date, currency: str,
) -> RecordedActivity:
    totals: dict[str, Decimal] = defaultdict(Decimal)
    terms: dict[str, Decimal] = defaultdict(Decimal)
    signs = set()
    for posting in postings:
        _check_currency(posting.currency, currency)
        for metric, amount in activity_contributions(posting).items():
            totals[metric] += amount
            if metric == "remaining_recorded_cash":
                signs.add("cash_inflows" if amount > 0 else "cash_outflows")

        if posting.economic_type == "earning":
            terms["base"] += posting.amount - posting.incentive_amount - posting.tip_amount
            terms["incentives"] += posting.incentive_amount
            terms["tips"] += posting.tip_amount
            if posting.deduction_amount:
                terms["deductions"] += posting.deduction_amount
        elif posting.economic_type == "expense" and posting.expense_type == "work_related":
            terms["work_expenses"] += posting.amount
        elif posting.economic_type in CASH_ADJUSTMENT_TYPES:
            terms["adjustments"] += posting.amount if posting.direction == "credit" else -posting.amount

    def measure(key, *, available=True):
        if available and key in totals:
            return ActivityValue(amount=quantize_money(totals[key]), coverage="recorded_only")
        return ActivityValue(amount=None, coverage="unknown")

    def breakdown(key):
        return quantize_money(terms[key]) if key in terms else None

    coverage = {
        "earned_income": "earned_income" in totals,
        "receipts": "received_cash" in totals,
        "work_expenses": "work_expenses" in terms,
        "personal_expenses": "personal_spending" in totals,
        "cash_inflows": "cash_inflows" in signs,
        "cash_outflows": "cash_outflows" in signs,
    }
    return RecordedActivity(
        start_date=start_date, end_date=end_date, currency=currency,
        earned_income=measure("earned_income"), received_cash=measure("received_cash"),
        work_costs=measure("work_costs"), personal_spending=measure("personal_spending"),
        net_work_earnings=measure("net_work_earnings", available=coverage["earned_income"] and "work_costs" in totals),
        remaining_recorded_cash=measure("remaining_recorded_cash", available=len(signs) == 2),
        base_earnings=breakdown("base"), incentives=breakdown("incentives"), tips=breakdown("tips"),
        recorded_platform_deductions=breakdown("deductions"), recorded_work_expenses=breakdown("work_expenses"),
        cash_adjustments=breakdown("adjustments"),
        missing_inputs=[name for name, available in coverage.items() if not available],
    )


def calculate_cash_flow_estimate(
    *,
    worker_id: uuid.UUID,
    opening_available_funds: Decimal,
    expected_inflows: Decimal,
    inflow_provenance: str,
    obligations: list[DetailedObligationInput],
    period_start: date | None = None,
    period_days: int = 7,
    currency: str = "INR",
) -> CashFlowEstimate:
    """Compute deterministic closing funds over a bounded forecast period (Section 13.3)."""
    if period_days < 1 or period_days > 365:
        raise FinancialCalculationError("period_days must be between 1 and 365")

    expected_currency = currency.strip().upper()
    opening = _validate_non_negative(Decimal(opening_available_funds), "opening_available_funds")
    inflows = _validate_non_negative(Decimal(expected_inflows), "expected_inflows")

    start = period_start or date.today()
    end = start + timedelta(days=period_days)

    included_items: list[CashFlowLineItem] = [
        CashFlowLineItem(
            label="Opening available funds",
            amount=quantize_money(opening),
            item_type="opening_funds",
            provenance="user_entered",
            included=True,
        )
    ]
    if inflows > Decimal("0.00"):
        included_items.append(
            CashFlowLineItem(
                label=f"Expected inflows ({period_days}-day period)",
                amount=quantize_money(inflows),
                item_type="expected_inflow",
                provenance=inflow_provenance,
                included=True,
            )
        )

    excluded_items: list[CashFlowLineItem] = []
    expected_outflows = Decimal("0.00")

    for ob in sorted(obligations, key=lambda o: o.due_date):
        _check_currency(ob.currency, expected_currency)
        ob_amt = _validate_non_negative(Decimal(ob.amount), "obligation.amount")

        in_window = start <= ob.due_date <= end
        if ob.status in {"upcoming", "overdue"} and in_window:
            expected_outflows += ob_amt
            included_items.append(
                CashFlowLineItem(
                    label=f"{ob.title} (due {ob.due_date.isoformat()})",
                    amount=quantize_money(ob_amt),
                    item_type="expected_outflow",
                    provenance="user_entered",
                    included=True,
                    note="Essential" if ob.is_essential else "Non-essential",
                )
            )
        else:
            reason = (
                f"Status is {ob.status}"
                if ob.status not in {"upcoming", "overdue"}
                else f"Due {ob.due_date.isoformat()} outside {start.isoformat()}..{end.isoformat()}"
            )
            excluded_items.append(
                CashFlowLineItem(
                    label=f"{ob.title} (due {ob.due_date.isoformat()})",
                    amount=quantize_money(ob_amt),
                    item_type="expected_outflow",
                    provenance="user_entered",
                    included=False,
                    note=reason,
                )
            )

    closing = opening + inflows - expected_outflows

    warnings: list[str] = []
    if inflow_provenance in {"estimated", "hypothetical"} and inflows > Decimal("0.00"):
        warnings.append(
            f"Expected inflows ({quantize_money(inflows)} {expected_currency}) are labelled '{inflow_provenance}' and are not guaranteed."
        )
    if expected_outflows == Decimal("0.00"):
        warnings.append(
            "No upcoming obligations fall inside this forecast window; closing funds exclude unentered bills or daily expenses."
        )
    if closing < Decimal("0.00"):
        warnings.append(
            f"Projected closing funds are negative ({quantize_money(closing)} {expected_currency}) under these assumptions."
        )

    assumptions = [
        f"Forecast window covers {start.isoformat()} through {end.isoformat()} ({period_days} days).",
        "Includes upcoming and overdue obligations due inside the forecast window.",
        "Daily variable living/work costs not entered as obligations are excluded unless factored into opening funds.",
    ]

    formula = (
        f"Opening funds ({quantize_money(opening)} {expected_currency}) "
        f"+ expected inflows ({quantize_money(inflows)} {expected_currency}) "
        f"- expected outflows ({quantize_money(expected_outflows)} {expected_currency}) "
        f"= {quantize_money(closing)} {expected_currency}"
    )

    return CashFlowEstimate(
        worker_id=worker_id,
        currency=expected_currency,
        period_start=start,
        period_end=end,
        period_days=period_days,
        opening_available_funds=quantize_money(opening),
        expected_inflows=quantize_money(inflows),
        expected_outflows=quantize_money(expected_outflows),
        estimated_closing_funds=quantize_money(closing),
        inflow_provenance=inflow_provenance,
        formula_explanation=formula,
        included_items=included_items,
        excluded_items=excluded_items,
        assumptions=assumptions,
        warnings=warnings,
    )


def calculate_safe_to_spend(
    *,
    worker_id: uuid.UUID,
    available_funds: Decimal,
    available_funds_provenance: str,
    expected_income: Decimal,
    expected_income_provenance: str,
    obligations: list[DetailedObligationInput],
    reserves: list[ReserveInput],
    chosen_reserve: Decimal | None = None,
    period_start: date | None = None,
    period_days: int = 7,
    currency: str = "INR",
    is_synthetic_profile: bool = False,
) -> SafeToSpendResponse:
    """Compute deterministic safe-to-spend estimate and shortfall check (Section 7.5 & 13.4)."""
    if period_days < 1 or period_days > 90:
        raise FinancialCalculationError("period_days must be between 1 and 90")

    expected_currency = currency.strip().upper()
    funds = _validate_non_negative(Decimal(available_funds), "available_funds")
    income = _validate_non_negative(Decimal(expected_income), "expected_income")

    start = period_start or date.today()
    end = start + timedelta(days=period_days)

    included_items: list[CashFlowLineItem] = [
        CashFlowLineItem(
            label="Available funds",
            amount=quantize_money(funds),
            item_type="opening_funds",
            provenance=available_funds_provenance,
            included=True,
        )
    ]
    if income > Decimal("0.00"):
        included_items.append(
            CashFlowLineItem(
                label=f"Expected income ({period_days}-day window)",
                amount=quantize_money(income),
                item_type="expected_inflow",
                provenance=expected_income_provenance,
                included=True,
                note="Not guaranteed if estimated",
            )
        )

    excluded_items: list[CashFlowLineItem] = []
    known_essential_expenses = Decimal("0.00")

    for ob in sorted(obligations, key=lambda o: o.due_date):
        _check_currency(ob.currency, expected_currency)
        ob_amt = _validate_non_negative(Decimal(ob.amount), "obligation.amount")

        in_window = start <= ob.due_date <= end
        if ob.is_essential and ob.status in {"upcoming", "overdue"} and in_window:
            known_essential_expenses += ob_amt
            included_items.append(
                CashFlowLineItem(
                    label=f"{ob.title} (due {ob.due_date.isoformat()})",
                    amount=quantize_money(ob_amt),
                    item_type="expected_outflow",
                    provenance="user_entered",
                    included=True,
                    note=f"Essential ({ob.category})",
                )
            )
        else:
            if not ob.is_essential:
                reason = "Marked non-essential"
            elif ob.status not in {"upcoming", "overdue"}:
                reason = f"Status is {ob.status}"
            else:
                reason = f"Due {ob.due_date.isoformat()} after {end.isoformat()}"
            excluded_items.append(
                CashFlowLineItem(
                    label=f"{ob.title} (due {ob.due_date.isoformat()})",
                    amount=quantize_money(ob_amt),
                    item_type="expected_outflow",
                    provenance="user_entered",
                    included=False,
                    note=reason,
                )
            )

    if chosen_reserve is not None:
        reserve_amount = _validate_non_negative(Decimal(chosen_reserve), "chosen_reserve")
        if reserve_amount > Decimal("0.00"):
            included_items.append(
                CashFlowLineItem(
                    label="Chosen emergency reserve",
                    amount=quantize_money(reserve_amount),
                    item_type="reserve",
                    provenance="user_entered",
                    included=True,
                )
            )
    else:
        reserve_amount = Decimal("0.00")
        for res in reserves:
            _check_currency(res.currency, expected_currency)
            res_amt = _validate_non_negative(Decimal(res.target_amount), "reserve.target_amount")
            reserve_amount += res_amt
            if res_amt > Decimal("0.00"):
                included_items.append(
                    CashFlowLineItem(
                        label=res.goal_name,
                        amount=quantize_money(res_amt),
                        item_type="reserve",
                        provenance="user_entered",
                        included=True,
                    )
                )

    raw_balance = funds + income - known_essential_expenses - reserve_amount
    if raw_balance < Decimal("0.00"):
        is_shortfall = True
        safe_to_spend = Decimal("0.00")
        shortfall = abs(raw_balance)
    else:
        is_shortfall = False
        safe_to_spend = raw_balance
        shortfall = Decimal("0.00")

    warnings: list[str] = []
    if known_essential_expenses == Decimal("0.00"):
        warnings.append(
            "No essential bills or obligations are recorded in this forecast window; do not treat the result as safe if rent, EMI, or debts are unentered."
        )
    if income > Decimal("0.00") and expected_income_provenance in {"estimated", "hypothetical"}:
        warnings.append(
            f"Expected income ({quantize_money(income)} {expected_currency}) is '{expected_income_provenance}' and not guaranteed."
        )
    if reserve_amount == Decimal("0.00"):
        warnings.append("No emergency reserve was subtracted in this calculation.")
    if is_shortfall:
        warnings.append(
            f"Estimated shortfall of {quantize_money(shortfall)} {expected_currency}: essential obligations and reserve exceed available funds + expected income."
        )
    if is_synthetic_profile:
        warnings.append("This profile uses synthetic demo data for testing and demonstration.")

    assumptions = [
        f"Forecast period: {start.isoformat()} to {end.isoformat()} ({period_days} days).",
        "Includes only upcoming/overdue essential obligations due within the selected period.",
        "This is a budgeting estimate based on user-entered inputs, not a financial guarantee.",
    ]

    formula_explanation = (
        f"Available funds ({quantize_money(funds)} {expected_currency}) "
        f"+ expected income ({quantize_money(income)} {expected_currency}) "
        f"- known essential expenses ({quantize_money(known_essential_expenses)} {expected_currency}) "
        f"- chosen reserve ({quantize_money(reserve_amount)} {expected_currency}) "
        f"= {quantize_money(raw_balance)} {expected_currency}"
    )

    return SafeToSpendResponse(
        worker_id=worker_id,
        currency=expected_currency,
        period_start=start,
        period_end=end,
        period_days=period_days,
        available_funds=quantize_money(funds),
        available_funds_provenance=available_funds_provenance,
        expected_income=quantize_money(income),
        expected_income_provenance=expected_income_provenance,
        known_essential_expenses=quantize_money(known_essential_expenses),
        chosen_reserve=quantize_money(reserve_amount),
        estimated_safe_to_spend=quantize_money(safe_to_spend),
        estimated_shortfall=quantize_money(shortfall),
        is_shortfall=is_shortfall,
        formula_explanation=formula_explanation,
        included_items=included_items,
        excluded_items=excluded_items,
        assumptions=assumptions,
        warnings=warnings,
        is_synthetic_profile=is_synthetic_profile,
    )


@dataclass(frozen=True)
class DatedEarningInput:
    earned_date: date
    gross_amount: Decimal
    incentive_amount: Decimal
    tip_amount: Decimal
    deduction_amount: Decimal
    currency: str


@dataclass(frozen=True)
class DatedExpenseInput:
    spent_date: date
    amount: Decimal
    currency: str
    expense_type: str


def calculate_financial_trends(
    *,
    worker_id: uuid.UUID,
    earnings: list[DatedEarningInput],
    expenses: list[DatedExpenseInput],
    as_of_date: date | None = None,
    days: int = 14,
    currency: str = "INR",
) -> FinancialTrendsResponse:
    """Compute chronological active-day gross, work costs, and net earnings."""
    if days < 3 or days > 90:
        raise FinancialCalculationError("days must be between 3 and 90")

    expected_currency = currency.strip().upper()
    end_date = as_of_date or date.today()
    start_date = end_date - timedelta(days=days - 1)

    buckets: dict[date, dict[str, Decimal]] = {}

    def _ensure_bucket(d: date) -> dict[str, Decimal]:
        if d not in buckets:
            buckets[d] = {
                "gross": Decimal("0.00"),
                "deductions": Decimal("0.00"),
                "work_exp": Decimal("0.00"),
                "household_exp": Decimal("0.00"),
            }
        return buckets[d]

    for item in earnings:
        _check_currency(item.currency, expected_currency)
        if start_date <= item.earned_date <= end_date:
            b = _ensure_bucket(item.earned_date)
            b["gross"] += (
                _validate_non_negative(Decimal(item.gross_amount), "gross_amount")
                + _validate_non_negative(Decimal(item.incentive_amount), "incentive_amount")
                + _validate_non_negative(Decimal(item.tip_amount), "tip_amount")
            )
            b["deductions"] += _validate_non_negative(
                Decimal(item.deduction_amount), "deduction_amount"
            )

    for exp in expenses:
        _check_currency(exp.currency, expected_currency)
        if start_date <= exp.spent_date <= end_date:
            b = _ensure_bucket(exp.spent_date)
            amt = _validate_non_negative(Decimal(exp.amount), "expense.amount")
            if exp.expense_type == "work_related":
                b["work_exp"] += amt
            elif exp.expense_type == "household":
                b["household_exp"] += amt

    points: list[FinancialTrendPoint] = []
    for d in sorted(buckets.keys()):
        b = buckets[d]
        net = b["gross"] - b["deductions"] - b["work_exp"]
        points.append(
            FinancialTrendPoint(
                date=d,
                label=d.strftime("%d %b"),
                gross_recorded_income=quantize_money(b["gross"]),
                platform_deductions=quantize_money(b["deductions"]),
                work_expenses=quantize_money(b["work_exp"]),
                household_expenses=quantize_money(b["household_exp"]),
                net_work_earnings=quantize_money(net),
            )
        )

    warnings: list[str] = []
    if not points:
        warnings.append(f"No earnings or expenses recorded in the last {days} days.")

    return FinancialTrendsResponse(
        worker_id=worker_id,
        currency=expected_currency,
        days=days,
        points=points,
        warnings=warnings,
    )
