"""Phase 20 Adaptive Savings and Financial Runway Engine.

Estimates reserve runway in exact Decimal arithmetic, discloses missing
denominators and unpaid obligations, and adapts weekly savings bands to
variable gig earnings without automatic debits, investment advice, or borrowing prompts.
"""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from app.models.ledger_backfill_v1 import KOLKATA
from app.models.tables import Expense, Obligation, SavingsGoal, Worker, utcnow
from app.schemas.savings import (
    AdaptiveContributionRange,
    SavingsRunwayOut,
    SavingsRunwayPlanRequest,
    UnpaidObligationSummary,
)
from app.services.financial_engine import quantize_money
from app.services.forecasting import (
    ForecastEarningPoint,
    ForecastExpensePoint,
    generate_forecast,
)

SAVINGS_DISCLAIMER = (
    "Educational & planning runway estimate only — no automatic debits, transfers, "
    "investment advice, or borrowing prompts are executed. Banking products remain sandbox/educational."
)


def compute_savings_runway(
    *,
    worker_id: uuid.UUID,
    is_synthetic: bool,
    currency: str,
    reserves: list[SavingsGoal],
    expenses: list[Expense],
    obligations: list[Obligation],
    earnings_points: list[ForecastEarningPoint],
    expense_points: list[ForecastExpensePoint],
    req: SavingsRunwayPlanRequest,
    as_of_date: date | None = None,
) -> SavingsRunwayOut:
    expected_currency = currency.strip().upper()
    ref_date = as_of_date or utcnow().astimezone(KOLKATA).date()
    window_start = ref_date - timedelta(days=29)
    horizon_end = ref_date + timedelta(days=req.horizon_days)

    available_reserve = (
        quantize_money(req.reserve_override)
        if req.reserve_override is not None
        else quantize_money(
            sum(
                (g.current_amount for g in reserves if g.currency.strip().upper() == expected_currency),
                Decimal("0.00"),
            )
        )
    )
    reserve_target = quantize_money(
        sum(
            (g.target_amount for g in reserves if g.currency.strip().upper() == expected_currency),
            Decimal("0.00"),
        )
    )

    unpaid_list: list[UnpaidObligationSummary] = []
    unpaid_total = Decimal("0.00")
    essential_obligations_horizon = Decimal("0.00")
    for ob in sorted(obligations, key=lambda o: o.due_date):
        if ob.currency.strip().upper() != expected_currency:
            continue
        if ob.status in {"upcoming", "overdue"}:
            unpaid_total += ob.amount
            unpaid_list.append(
                UnpaidObligationSummary(
                    id=ob.id,
                    title=ob.title,
                    amount=quantize_money(ob.amount),
                    due_date=ob.due_date,
                    is_essential=ob.is_essential,
                    status=ob.status,
                )
            )
            if ob.is_essential and ob.due_date <= horizon_end:
                essential_obligations_horizon += ob.amount
    unpaid_total = quantize_money(unpaid_total)

    recorded_household_30d = Decimal("0.00")
    for x in expenses:
        if x.currency.strip().upper() == expected_currency and x.expense_type == "household":
            d = x.spent_at.date()
            if window_start <= d <= ref_date:
                recorded_household_30d += x.amount

    missing_flags: list[str] = []
    if req.daily_essentials_override is not None:
        if req.daily_essentials_override > Decimal("0.00"):
            daily_essentials: Decimal | None = quantize_money(req.daily_essentials_override)
            denominator_source = "user_corrected"
        else:
            daily_essentials = None
            denominator_source = "unknown"
            missing_flags.append("Daily essential outflow override is zero; runway days cannot be divided by zero.")
    else:
        combined_essentials = recorded_household_30d + essential_obligations_horizon
        if combined_essentials > Decimal("0.00"):
            daily_essentials = quantize_money(combined_essentials / Decimal("30.00"))
            denominator_source = "recorded_essentials_30d"
        else:
            daily_essentials = None
            denominator_source = "unknown"
            missing_flags.append(
                "No recorded household essentials or upcoming essential obligations to form a reliable daily outflow denominator."
            )

    if available_reserve == Decimal("0.00"):
        missing_flags.append("Available reserve balance is currently ₹0.00.")
    if unpaid_total > Decimal("0.00"):
        missing_flags.append(f"Unpaid obligations totalling ₹{unpaid_total} remain due separately from reserve.")

    if daily_essentials is not None and daily_essentials > Decimal("0.00"):
        runway_status = "estimated"
        runway_days: Decimal | None = quantize_money(available_reserve / daily_essentials)
        target_reserve_needed: Decimal | None = quantize_money(
            daily_essentials * Decimal(req.target_runway_days)
        )
    else:
        runway_status = "unknown_denominator"
        runway_days = None
        target_reserve_needed = None

    fc = generate_forecast(
        worker_id=worker_id,
        is_synthetic=is_synthetic,
        horizon_days=7,
        currency=expected_currency,
        earnings=earnings_points,
        expenses=expense_points,
        pending_settlements=[],
        obligations=[],
        as_of_date=ref_date,
    )
    demand_factor = max(
        Decimal("0.00"),
        Decimal("1.00") - (req.hypothetical_income_drop_pct / Decimal("100.00")),
    )
    weekly_net_low = max(
        Decimal("0.00"),
        (fc.income_band.horizon_low - fc.work_expense_band.horizon_high) * demand_factor,
    )
    weekly_net_exp = max(
        Decimal("0.00"),
        (fc.income_band.horizon_expected - fc.work_expense_band.horizon_expected) * demand_factor,
    )
    low_week_contrib = quantize_money(weekly_net_low * Decimal("0.05"))
    typical_week_contrib = quantize_money(weekly_net_exp * Decimal("0.10"))

    goal_target = target_reserve_needed if target_reserve_needed is not None else reserve_target
    gap = quantize_money(max(Decimal("0.00"), goal_target - available_reserve))
    weeks_needed = (
        quantize_money(gap / typical_week_contrib)
        if gap > Decimal("0.00") and typical_week_contrib > Decimal("0.00")
        else (Decimal("0.00") if gap == Decimal("0.00") else None)
    )

    assumptions = [
        f"Runway = available_reserve (₹{available_reserve}) / daily_essential_outflow ({f'₹{daily_essentials}' if daily_essentials else 'unknown'}).",
        f"Forecast savings capacity uses 5% of low-week net surplus and 10% of typical-week net surplus (income drop modifier: -{req.hypothetical_income_drop_pct}%).",
        "No automatic bank debits, transfers, or borrowing recommendations are generated.",
    ]

    return SavingsRunwayOut(
        worker_id=worker_id,
        currency=expected_currency,
        as_of_date=ref_date,
        runway_status=runway_status,
        available_reserve_total=available_reserve,
        reserve_target_total=reserve_target,
        daily_essential_outflow=daily_essentials,
        denominator_source=denominator_source,
        estimated_runway_days=runway_days,
        target_runway_days=req.target_runway_days,
        target_reserve_needed=target_reserve_needed,
        unpaid_obligations_total=unpaid_total,
        unpaid_obligations=unpaid_list,
        adaptive_plan=AdaptiveContributionRange(
            low_earnings_week=low_week_contrib,
            typical_week=typical_week_contrib,
            target_gap_amount=gap,
            estimated_weeks_to_target=weeks_needed,
            note="Flexible weekly savings band adjusts automatically on slow weeks without penalties or forced debits.",
        ),
        missing_data_flags=missing_flags,
        assumptions=assumptions,
        transfers_executed=False,
        automatic_debits_enabled=False,
        disclaimer=SAVINGS_DISCLAIMER,
    )
