"""Personal Financial Digital Twin & Exponential Smoothing Income Range Engine (Phases 11 & 12)."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import uuid

from app.schemas.intelligence import (
    DigitalTwinDayPoint,
    DigitalTwinIncomeForecast,
    DigitalTwinRequest,
    DigitalTwinResponse,
)
from app.services.financial_engine import (
    DetailedObligationInput,
    FinancialCalculationError,
    quantize_money,
)
from app.services.forecasting import (
    ForecastEarningPoint,
    PendingSettlementPoint,
    generate_forecast,
)


@dataclass(frozen=True)
class TwinEarningPoint:
    earned_date: date
    net_of_deductions: Decimal
    currency: str


@dataclass(frozen=True)
class TwinExpensePoint:
    spent_date: date
    category: str
    amount: Decimal
    expense_type: str
    currency: str


def forecast_income_band(
    *,
    earnings: list[TwinEarningPoint],
    expenses: list[TwinExpensePoint],
    daily_income_override: Decimal | None = None,
    daily_work_cost_override: Decimal | None = None,
    currency: str = "INR",
) -> tuple[DigitalTwinIncomeForecast, Decimal, Decimal]:
    """Estimate daily income range (low/expected/high) using exponential smoothing + backtest."""
    expected_currency = currency.strip().upper()
    daily_totals: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for e in earnings:
        if e.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch: expected {expected_currency}, found {e.currency}"
            )
        if e.net_of_deductions < Decimal("0.00"):
            raise FinancialCalculationError("Net earning cannot be negative")
        daily_totals[e.earned_date] += e.net_of_deductions

    fuel_total = Decimal("0.00")
    other_work_total = Decimal("0.00")
    for x in expenses:
        if x.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch: expected {expected_currency}, found {x.currency}"
            )
        if x.expense_type == "work_related":
            cat_l = x.category.lower()
            if any(k in cat_l for k in ("fuel", "petrol", "diesel", "cng")):
                fuel_total += x.amount
            else:
                other_work_total += x.amount

    active_days = max(1, len(daily_totals))
    # Spread recorded fuel/other work costs over active working days (and calendar factor ~0.75)
    daily_fuel_base = (
        quantize_money(fuel_total / Decimal(active_days))
        if fuel_total > Decimal("0.00")
        else Decimal("0.00")
    )
    daily_other_work_base = (
        quantize_money(other_work_total / Decimal(active_days))
        if other_work_total > Decimal("0.00")
        else Decimal("0.00")
    )
    if daily_work_cost_override is not None:
        daily_fuel_base = quantize_money(daily_work_cost_override)
        daily_other_work_base = Decimal("0.00")

    daily_work_cost = quantize_money(daily_fuel_base + daily_other_work_base)

    if daily_income_override is not None:
        mid = quantize_money(daily_income_override)
        low = quantize_money(mid * Decimal("0.80"))
        high = quantize_money(mid * Decimal("1.15"))
        forecast = DigitalTwinIncomeForecast(
            method="user_override",
            daily_low=low,
            daily_expected=mid,
            daily_high=high,
            daily_work_cost_baseline=daily_work_cost,
            backtest_mape_pct=None,
            uncertainty_note="Using user-specified expected daily income with +/-15-20% illustrative range.",
        )
        return forecast, daily_fuel_base, daily_other_work_base

    ordered_dates = sorted(daily_totals.keys())
    series = [daily_totals[d] for d in ordered_dates]

    if len(series) < 3:
        avg = (
            quantize_money(sum(series, Decimal("0.00")) / Decimal(len(series)))
            if series
            else Decimal("0.00")
        )
        low = quantize_money(avg * Decimal("0.70"))
        high = quantize_money(avg * Decimal("1.20"))
        forecast = DigitalTwinIncomeForecast(
            method="insufficient_history_fallback",
            daily_low=low,
            daily_expected=avg,
            daily_high=high,
            daily_work_cost_baseline=daily_work_cost,
            backtest_mape_pct=None,
            uncertainty_note=(
                f"Only {len(series)} active day(s) recorded; showing wide +/-20-30% range until more history is logged."
            ),
        )
        return forecast, daily_fuel_base, daily_other_work_base

    # Single exponential smoothing (alpha = 0.35) + historical one-step-ahead backtest
    alpha = Decimal("0.35")
    one_minus_alpha = Decimal("1.00") - alpha
    level = series[0]
    abs_errors: list[Decimal] = []
    pct_errors: list[Decimal] = []

    for actual in series[1:]:
        err = abs(actual - level)
        abs_errors.append(err)
        if actual > Decimal("0.00"):
            pct_errors.append((err / actual) * Decimal("100.00"))
        level = alpha * actual + one_minus_alpha * level

    mad = (
        sum(abs_errors, Decimal("0.00")) / Decimal(len(abs_errors))
        if abs_errors
        else level * Decimal("0.15")
    )
    spread = max(mad, level * Decimal("0.10"))
    expected = quantize_money(level)
    low = quantize_money(max(Decimal("0.00"), expected - spread))
    high = quantize_money(expected + spread)
    mape = (
        quantize_money(sum(pct_errors, Decimal("0.00")) / Decimal(len(pct_errors)))
        if pct_errors
        else None
    )

    forecast = DigitalTwinIncomeForecast(
        method="exponential_smoothing",
        daily_low=low,
        daily_expected=expected,
        daily_high=high,
        daily_work_cost_baseline=daily_work_cost,
        backtest_mape_pct=mape,
        uncertainty_note=(
            f"Exponential smoothing (alpha=0.35) across {len(series)} active days; "
            "range reflects historical day-to-day variability and is not guaranteed."
        ),
    )
    return forecast, daily_fuel_base, daily_other_work_base


def simulate_digital_twin(
    *,
    worker_id: uuid.UUID,
    request: DigitalTwinRequest,
    earnings: list[TwinEarningPoint],
    expenses: list[TwinExpensePoint],
    obligations: list[DetailedObligationInput],
    pending_settlements: list[PendingSettlementPoint] | None = None,
    protection_reserve_available: Decimal = Decimal("0.00"),
    as_of_date: date | None = None,
) -> DigitalTwinResponse:
    """Project a deterministic 30-day (or N-day) Personal Financial Digital Twin timeline."""
    expected_currency = request.currency.strip().upper()
    start = as_of_date or date.today()

    forecast, daily_fuel_base, daily_other_work_base = forecast_income_band(
        earnings=earnings,
        expenses=expenses,
        daily_income_override=request.assumed_daily_income_override,
        daily_work_cost_override=request.assumed_daily_work_cost_override,
        currency=expected_currency,
    )

    fc_summary = generate_forecast(
        worker_id=worker_id,
        is_synthetic=True,
        horizon_days=request.horizon_days,
        currency=expected_currency,
        earnings=[
            ForecastEarningPoint(
                earned_date=e.earned_date,
                net_of_deductions=e.net_of_deductions,
                currency=e.currency,
            )
            for e in earnings
        ],
        expenses=[],
        pending_settlements=pending_settlements or [],
        obligations=obligations,
        as_of_date=start,
    )

    # Index scheduled obligations inside horizon
    ob_by_date: dict[date, list[DetailedObligationInput]] = defaultdict(list)
    for ob in obligations:
        if ob.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch in obligations: expected {expected_currency}, found {ob.currency}"
            )
        if ob.status in {"upcoming", "overdue"}:
            ob_by_date[ob.due_date].append(ob)

    # Index pending settlements inside horizon (shifted by payout_delay_days when active)
    settlement_by_date: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    if request.include_pending_settlements and pending_settlements:
        for s in pending_settlements:
            if s.currency.strip().upper() != expected_currency:
                raise FinancialCalculationError(
                    f"Currency mismatch in settlements: expected {expected_currency}, found {s.currency}"
                )
            if s.remaining_expected > Decimal("0.00"):
                effective_due = s.due_date + timedelta(days=request.payout_delay_days)
                settlement_by_date[effective_due] += s.remaining_expected

    fuel_multiplier = Decimal("1.00") + (request.fuel_cost_change_pct / Decimal("100.00"))
    adjusted_fuel_daily = quantize_money(max(Decimal("0.00"), daily_fuel_base * fuel_multiplier))
    adjusted_work_cost_daily = quantize_money(adjusted_fuel_daily + daily_other_work_base)

    # Scale active-day average to calendar day expectation (~6 working days/week = 0.85) and reduced demand
    work_day_factor = Decimal("0.85")
    demand_factor = max(Decimal("0.00"), Decimal("1.00") - (request.demand_drop_pct / Decimal("100.00")))
    cal_low = quantize_money(forecast.daily_low * work_day_factor * demand_factor)
    cal_expected = quantize_money(forecast.daily_expected * work_day_factor * demand_factor)
    cal_high = quantize_money(forecast.daily_high * work_day_factor * demand_factor)
    cal_work_cost = quantize_money(
        adjusted_work_cost_daily * work_day_factor * (Decimal("0.00") if demand_factor == Decimal("0.00") else Decimal("1.00"))
    )

    bal_low = Decimal(request.opening_available_cash)
    bal_expected = Decimal(request.opening_available_cash)
    bal_high = Decimal(request.opening_available_cash)

    lowest_expected = bal_expected
    lowest_date = start
    first_shortfall_date: date | None = None

    total_inflows = Decimal("0.00")
    total_pending_settlements = Decimal("0.00")
    total_work_costs = Decimal("0.00")
    total_obligations = Decimal("0.00")
    total_extra = Decimal("0.00")

    delayed_amt = Decimal(request.delayed_payout_amount)
    delay_release_day = 1 + request.payout_delay_days if delayed_amt > Decimal("0.00") else None

    timeline: list[DigitalTwinDayPoint] = []
    off_end = request.days_off_start_day + request.days_off - 1

    for day_idx in range(1, request.horizon_days + 1):
        cur_date = start + timedelta(days=day_idx - 1)
        is_off = request.days_off > 0 and (request.days_off_start_day <= day_idx <= off_end)
        events: list[str] = []

        if is_off:
            in_low = Decimal("0.00")
            in_exp = Decimal("0.00")
            in_high = Decimal("0.00")
            work_cost = Decimal("0.00")
            events.append("Day off (no shift earnings or fuel)")
        else:
            in_low = cal_low
            in_exp = cal_expected
            in_high = cal_high
            work_cost = cal_work_cost
            if request.demand_drop_pct >= Decimal("100.00") and day_idx == 1:
                events.append("No-income stress test (100% demand drop)")
            elif request.demand_drop_pct > Decimal("0.00") and day_idx == 1:
                events.append(f"Reduced demand (-{quantize_money(request.demand_drop_pct)}%)")

        # Apply payout delay timing shift
        if delayed_amt > Decimal("0.00") and request.payout_delay_days > 0:
            if day_idx == 1:
                in_low = max(Decimal("0.00"), in_low - delayed_amt)
                in_exp = max(Decimal("0.00"), in_exp - delayed_amt)
                in_high = max(Decimal("0.00"), in_high - delayed_amt)
                events.append(f"Payout delayed (-₹{quantize_money(delayed_amt)})")
            elif delay_release_day == day_idx:
                in_low += delayed_amt
                in_exp += delayed_amt
                in_high += delayed_amt
                events.append(f"Delayed payout received (+₹{quantize_money(delayed_amt)})")

        # Pending settlements due on cur_date (plus past-due on day 1 if unshifted)
        sett_inflow = Decimal(settlement_by_date.get(cur_date, Decimal("0.00")))
        if day_idx == 1:
            for d_sett, amt_sett in settlement_by_date.items():
                if d_sett < start:
                    sett_inflow += amt_sett
        if sett_inflow > Decimal("0.00"):
            in_low += sett_inflow
            in_exp += sett_inflow
            in_high += sett_inflow
            total_pending_settlements += sett_inflow
            events.append(f"Pending settlement (+₹{quantize_money(sett_inflow)})")

        # Obligations due on cur_date (plus overdue on day 1)
        ob_outflow = Decimal("0.00")
        due_today = list(ob_by_date.get(cur_date, []))
        if day_idx == 1:
            for d_ob, list_obs in ob_by_date.items():
                if d_ob < start:
                    due_today.extend(list_obs)

        for ob in due_today:
            ob_outflow += ob.amount
            events.append(f"Bill due: {ob.title} (-₹{quantize_money(ob.amount)})")

        # Extra scenario outflows (repair + new recurring)
        extra_outflow = Decimal("0.00")
        if request.repair_expense > Decimal("0.00") and day_idx == request.repair_day:
            extra_outflow += request.repair_expense
            events.append(f"Repair cost (-₹{quantize_money(request.repair_expense)})")

        if request.new_recurring_expense > Decimal("0.00"):
            if request.new_recurring_frequency == "weekly" and (day_idx - 1) % 7 == 0:
                extra_outflow += request.new_recurring_expense
                events.append(
                    f"New weekly expense (-₹{quantize_money(request.new_recurring_expense)})"
                )
            elif request.new_recurring_frequency == "monthly" and day_idx == 15:
                extra_outflow += request.new_recurring_expense
                events.append(
                    f"New monthly expense (-₹{quantize_money(request.new_recurring_expense)})"
                )

        total_out = work_cost + ob_outflow + extra_outflow
        bal_low = quantize_money(bal_low + in_low - total_out)
        bal_expected = quantize_money(bal_expected + in_exp - total_out)
        bal_high = quantize_money(bal_high + in_high - total_out)

        total_inflows += in_exp
        total_work_costs += work_cost
        total_obligations += ob_outflow
        total_extra += extra_outflow

        if bal_expected < lowest_expected:
            lowest_expected = bal_expected
            lowest_date = cur_date
        if bal_expected < Decimal("0.00") and first_shortfall_date is None:
            first_shortfall_date = cur_date

        timeline.append(
            DigitalTwinDayPoint(
                day_index=day_idx,
                date=cur_date,
                label=cur_date.strftime("%d %b"),
                is_day_off=is_off,
                projected_inflow=quantize_money(in_exp),
                pending_settlement_inflow=quantize_money(sett_inflow),
                projected_work_cost=quantize_money(work_cost),
                obligation_outflow=quantize_money(ob_outflow),
                extra_scenario_outflow=quantize_money(extra_outflow),
                closing_low=bal_low,
                closing_expected=bal_expected,
                closing_high=bal_high,
                events=events,
            )
        )

    total_projected_net = quantize_money(total_inflows - total_work_costs)
    reserve_avail = quantize_money(max(Decimal("0.00"), protection_reserve_available))
    if first_shortfall_date is None and lowest_expected >= Decimal("500.00"):
        protection_status = "covered_buffer"
        protection_summary = (
            f"Projected cash stays positive (lowest ₹{quantize_money(lowest_expected)}). "
            f"Recorded emergency reserve: ₹{reserve_avail}."
        )
    elif first_shortfall_date is not None and reserve_avail >= abs(lowest_expected):
        protection_status = "reserve_backstop"
        protection_summary = (
            f"Recorded savings reserve (₹{reserve_avail}) can cover the projected shortfall of "
            f"₹{quantize_money(abs(lowest_expected))}."
        )
    elif first_shortfall_date is not None:
        protection_status = "shortfall_risk"
        protection_summary = (
            f"Shortfall risk of ₹{quantize_money(abs(lowest_expected))} exceeds recorded reserve "
            f"(₹{reserve_avail}); review non-essential outflows or due dates."
        )
    else:
        protection_status = "thin_buffer"
        protection_summary = (
            f"Buffer narrows to ₹{quantize_money(lowest_expected)} with ₹{reserve_avail} in recorded reserve."
        )

    assumptions = [
        "30-day timeline models a 6-day/week active work cadence (calendar multiplier 0.85 on active-day forecast).",
        f"Fuel/operating cost adjustment applied: {request.fuel_cost_change_pct:+}%; demand drop applied: -{quantize_money(request.demand_drop_pct)}%.",
        "Scheduled obligations and pending settlements are evaluated on their due dates and kept separate from historical ledger rows.",
        "This Digital Twin is a hypothetical simulation only — it does not mutate transactions and never recommends extra hours, speeding, or unsafe shifts.",
    ]

    warnings: list[str] = []
    if first_shortfall_date is not None:
        warnings.append(
            f"Projected expected balance turns negative on {first_shortfall_date.isoformat()} "
            f"(lowest projected balance: {quantize_money(lowest_expected)} {expected_currency} on {lowest_date.isoformat()})."
        )
    if total_obligations == Decimal("0.00"):
        warnings.append(
            "No scheduled obligations found inside this horizon; add rent/EMI dates for a complete stress test."
        )
    if forecast.method == "insufficient_history_fallback":
        warnings.append(forecast.uncertainty_note)

    return DigitalTwinResponse(
        worker_id=worker_id,
        currency=expected_currency,
        horizon_days=request.horizon_days,
        opening_available_cash=quantize_money(request.opening_available_cash),
        income_forecast=forecast,
        ending_expected_balance=timeline[-1].closing_expected,
        ending_low_balance=timeline[-1].closing_low,
        ending_high_balance=timeline[-1].closing_high,
        lowest_expected_balance=quantize_money(lowest_expected),
        lowest_balance_date=lowest_date,
        first_shortfall_date=first_shortfall_date,
        total_projected_inflows=quantize_money(total_inflows),
        total_projected_work_costs=quantize_money(total_work_costs),
        total_projected_net_earnings=total_projected_net,
        total_pending_settlements=quantize_money(total_pending_settlements),
        total_scheduled_obligations=quantize_money(total_obligations),
        total_extra_scenario_costs=quantize_money(total_extra),
        is_hypothetical=True,
        protection_status=protection_status,
        protection_summary=protection_summary,
        forecast_model_name=fc_summary.model_name,
        forecast_status=fc_summary.status,
        timeline=timeline,
        assumptions=assumptions,
        warnings=warnings,
    )
