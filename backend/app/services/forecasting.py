"""Phase 15 Income & Expense Forecasting Engine with Time-Ordered Backtesting.

All calculations use exact Decimal arithmetic and strictly causal (no look-ahead)
walk-forward evaluation across naive median, weekday median, exponential smoothing,
and seasonal weekday blend baselines.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json
from statistics import median
import uuid

from app.schemas.forecasts import (
    ForecastBand,
    ForecastDayEstimate,
    ForecastModelMetric,
    ForecastResponse,
)
from app.services.financial_engine import (
    DetailedObligationInput,
    FinancialCalculationError,
    quantize_money,
)

MODEL_VERSION = "forecast-v1"
FORECAST_DISCLAIMER = (
    "Forecasts estimate possible ranges from past records and are not guaranteed or promised income."
)


@dataclass(frozen=True)
class ForecastEarningPoint:
    earned_date: date
    net_of_deductions: Decimal
    currency: str


@dataclass(frozen=True)
class ForecastExpensePoint:
    spent_date: date
    amount: Decimal
    expense_type: str
    currency: str


@dataclass(frozen=True)
class PendingSettlementPoint:
    due_date: date
    remaining_expected: Decimal
    currency: str


def _decimal_median(values: list[Decimal]) -> Decimal:
    if not values:
        return Decimal("0.00")
    ordered = sorted(values)
    return quantize_money(Decimal(str(median(ordered))))


def _compute_snapshot_hash(
    *,
    earnings: list[ForecastEarningPoint],
    expenses: list[ForecastExpensePoint],
    pending_settlements: list[PendingSettlementPoint],
    obligations: list[DetailedObligationInput],
    as_of_date: date,
    horizon_days: int,
    currency: str,
) -> str:
    payload = {
        "as_of_date": as_of_date.isoformat(),
        "horizon_days": horizon_days,
        "currency": currency,
        "earnings": sorted(
            (e.earned_date.isoformat(), str(quantize_money(e.net_of_deductions)))
            for e in earnings
        ),
        "expenses": sorted(
            (x.spent_date.isoformat(), x.expense_type, str(quantize_money(x.amount)))
            for x in expenses
        ),
        "settlements": sorted(
            (s.due_date.isoformat(), str(quantize_money(s.remaining_expected)))
            for s in pending_settlements
        ),
        "obligations": sorted(
            (o.due_date.isoformat(), o.status, str(quantize_money(o.amount)))
            for o in obligations
        ),
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _predict_model_step(
    *,
    model_name: str,
    prior_dates: list[date],
    prior_values: list[Decimal],
    target_date: date,
) -> tuple[Decimal, Decimal, Decimal]:
    """Predict (low, expected, high) for target_date using strictly prior history."""
    overall_med = _decimal_median(prior_values)

    if model_name == "naive_median":
        pred = overall_med
        residuals = [abs(v - overall_med) for v in prior_values]
        spread = max(_decimal_median(residuals), pred * Decimal("0.15"), Decimal("50.00") if pred > 0 else Decimal("0.00"))
        return (
            quantize_money(max(Decimal("0.00"), pred - spread)),
            quantize_money(pred),
            quantize_money(pred + spread),
        )

    if model_name == "weekday_median":
        wd = target_date.weekday()
        same_wd = [v for d, v in zip(prior_dates, prior_values) if d.weekday() == wd]
        pred = _decimal_median(same_wd) if same_wd else overall_med
        ref_vals = same_wd if len(same_wd) >= 2 else prior_values
        residuals = [abs(v - pred) for v in ref_vals]
        spread = max(_decimal_median(residuals), pred * Decimal("0.15"), Decimal("50.00") if pred > 0 else Decimal("0.00"))
        return (
            quantize_money(max(Decimal("0.00"), pred - spread)),
            quantize_money(pred),
            quantize_money(pred + spread),
        )

    if model_name == "exponential_smoothing":
        alpha = Decimal("0.35")
        one_minus = Decimal("1.00") - alpha
        level = prior_values[0]
        errs: list[Decimal] = []
        for actual in prior_values[1:]:
            errs.append(abs(actual - level))
            level = alpha * actual + one_minus * level
        pred = quantize_money(level)
        mad = (
            sum(errs, Decimal("0.00")) / Decimal(len(errs))
            if errs
            else pred * Decimal("0.20")
        )
        spread = max(mad, pred * Decimal("0.15"))
        return (
            quantize_money(max(Decimal("0.00"), pred - spread)),
            pred,
            quantize_money(pred + spread),
        )

    # seasonal_weekday_blend: 50% weekday_median + 50% exponential_smoothing
    wd = target_date.weekday()
    same_wd = [v for d, v in zip(prior_dates, prior_values) if d.weekday() == wd]
    wd_pred = _decimal_median(same_wd) if same_wd else overall_med
    alpha = Decimal("0.35")
    one_minus = Decimal("1.00") - alpha
    level = prior_values[0]
    errs = []
    for actual in prior_values[1:]:
        errs.append(abs(actual - level))
        level = alpha * actual + one_minus * level
    pred = quantize_money((wd_pred + level) / Decimal("2.00"))
    mad = sum(errs, Decimal("0.00")) / Decimal(len(errs)) if errs else pred * Decimal("0.20")
    spread = max(mad, pred * Decimal("0.15"))
    return (
        quantize_money(max(Decimal("0.00"), pred - spread)),
        pred,
        quantize_money(pred + spread),
    )


def _walk_forward_backtest(
    *,
    model_name: str,
    dates: list[date],
    values: list[Decimal],
    warmup: int,
) -> ForecastModelMetric:
    """Strictly causal walk-forward backtest with zero look-ahead leakage."""
    abs_errors: list[Decimal] = []
    pct_errors: list[Decimal] = []
    covered = 0

    for idx in range(warmup, len(values)):
        low, pred, high = _predict_model_step(
            model_name=model_name,
            prior_dates=dates[:idx],
            prior_values=values[:idx],
            target_date=dates[idx],
        )
        actual = values[idx]
        err = abs(actual - pred)
        abs_errors.append(err)
        if actual > Decimal("0.00"):
            pct_errors.append((err / actual) * Decimal("100.00"))
        if low <= actual <= high:
            covered += 1

    n_eval = len(abs_errors)
    if n_eval == 0:
        return ForecastModelMetric(
            model_name=model_name,
            mae=Decimal("0.00"),
            mape_pct=None,
            interval_coverage_pct=Decimal("0.00"),
            eval_points=0,
            selected=False,
        )

    mae = quantize_money(sum(abs_errors, Decimal("0.00")) / Decimal(n_eval))
    mape = (
        quantize_money(sum(pct_errors, Decimal("0.00")) / Decimal(len(pct_errors)))
        if pct_errors
        else None
    )
    coverage = quantize_money((Decimal(covered) / Decimal(n_eval)) * Decimal("100.00"))
    return ForecastModelMetric(
        model_name=model_name,
        mae=mae,
        mape_pct=mape,
        interval_coverage_pct=coverage,
        eval_points=n_eval,
        selected=False,
    )


def _forecast_expense_band(
    *,
    work_daily: dict[date, Decimal],
    calendar_dates: list[date],
    horizon_days: int,
) -> ForecastBand:
    """Estimate daily & horizon work-related expense band using backtested baselines."""
    if not work_daily:
        zero = Decimal("0.00")
        return ForecastBand(
            daily_low=zero, daily_expected=zero, daily_high=zero,
            horizon_low=zero, horizon_expected=zero, horizon_high=zero,
        )
    series = [work_daily.get(d, Decimal("0.00")) for d in calendar_dates]
    if len(work_daily) < 3 or len(calendar_dates) < 6:
        avg = quantize_money(sum(work_daily.values(), Decimal("0.00")) / Decimal(max(1, len(calendar_dates))))
        low = quantize_money(avg * Decimal("0.70"))
        high = quantize_money(avg * Decimal("1.30"))
    else:
        warmup = min(max(3, len(calendar_dates) // 3), 7)
        metrics = [
            _walk_forward_backtest(model_name=name, dates=calendar_dates, values=series, warmup=warmup)
            for name in ("naive_median", "weekday_median", "exponential_smoothing")
        ]
        best = min(metrics, key=lambda m: m.mae)
        low, avg, high = _predict_model_step(
            model_name=best.model_name,
            prior_dates=calendar_dates,
            prior_values=series,
            target_date=calendar_dates[-1] + timedelta(days=1),
        )
    h = Decimal(horizon_days)
    return ForecastBand(
        daily_low=low,
        daily_expected=avg,
        daily_high=high,
        horizon_low=quantize_money(low * h),
        horizon_expected=quantize_money(avg * h),
        horizon_high=quantize_money(high * h),
    )


def generate_forecast(
    *,
    worker_id: uuid.UUID,
    is_synthetic: bool,
    horizon_days: int,
    currency: str,
    earnings: list[ForecastEarningPoint],
    expenses: list[ForecastExpensePoint],
    pending_settlements: list[PendingSettlementPoint],
    obligations: list[DetailedObligationInput],
    as_of_date: date | None = None,
) -> ForecastResponse:
    """Compute a backtested income and expense forecast without look-ahead leakage."""
    expected_currency = currency.strip().upper()
    ref_date = as_of_date or date.today()
    mode = "synthetic" if is_synthetic else "live_ledger"

    daily_income: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for e in earnings:
        if e.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch: expected {expected_currency}, found {e.currency}"
            )
        if e.net_of_deductions < Decimal("0.00"):
            raise FinancialCalculationError("Net earning cannot be negative")
        if e.earned_date <= ref_date:
            daily_income[e.earned_date] += e.net_of_deductions

    daily_work_expenses: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for x in expenses:
        if x.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch: expected {expected_currency}, found {x.currency}"
            )
        if x.amount < Decimal("0.00"):
            raise FinancialCalculationError("Expense amount cannot be negative")
        if x.expense_type == "work_related" and x.spent_date <= ref_date:
            daily_work_expenses[x.spent_date] += x.amount

    settlements_by_date: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for s in pending_settlements:
        if s.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch in settlements: expected {expected_currency}, found {s.currency}"
            )
        if ref_date < s.due_date <= ref_date + timedelta(days=horizon_days) and s.remaining_expected > 0:
            settlements_by_date[s.due_date] += s.remaining_expected

    obligations_by_date: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    for ob in obligations:
        if ob.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch in obligations: expected {expected_currency}, found {ob.currency}"
            )
        if ob.status in {"upcoming", "overdue"} and ref_date < ob.due_date <= ref_date + timedelta(days=horizon_days):
            obligations_by_date[ob.due_date] += ob.amount

    snapshot_hash = _compute_snapshot_hash(
        earnings=earnings,
        expenses=expenses,
        pending_settlements=pending_settlements,
        obligations=obligations,
        as_of_date=ref_date,
        horizon_days=horizon_days,
        currency=expected_currency,
    )

    active_dates = sorted(daily_income.keys())
    sample_active_days = len(active_dates)

    if active_dates:
        history_end = ref_date if ref_date in daily_income else max(active_dates[-1], ref_date - timedelta(days=1))
        window_start = max(active_dates[0], history_end - timedelta(days=89))
        calendar_dates = [
            window_start + timedelta(days=offset)
            for offset in range((history_end - window_start).days + 1)
        ]
    else:
        calendar_dates = []

    sample_calendar_days = len(calendar_dates)
    active_in_window = sum(1 for d in calendar_dates if d in daily_income)
    missing_days_count = max(0, sample_calendar_days - active_in_window)
    irregular_schedule = (
        sample_calendar_days >= 5 and Decimal(missing_days_count) / Decimal(sample_calendar_days) > Decimal("0.35")
    )

    warnings: list[str] = []
    if irregular_schedule:
        warnings.append(
            f"Irregular schedule detected ({missing_days_count} of {sample_calendar_days} days had no recorded shifts)."
        )

    work_expense_band = _forecast_expense_band(
        work_daily=daily_work_expenses,
        calendar_dates=calendar_dates or [ref_date],
        horizon_days=horizon_days,
    )

    # Sparse history fallback (< 3 active days)
    if sample_active_days < 3:
        active_vals = [daily_income[d] for d in active_dates]
        avg_active = (
            quantize_money(sum(active_vals, Decimal("0.00")) / Decimal(len(active_vals)))
            if active_vals
            else Decimal("0.00")
        )
        cal_factor = (
            Decimal(active_in_window) / Decimal(sample_calendar_days)
            if sample_calendar_days > 0
            else Decimal("0.00")
        )
        daily_exp = quantize_money(avg_active * cal_factor)
        daily_low = quantize_money(daily_exp * Decimal("0.65"))
        daily_high = quantize_money(daily_exp * Decimal("1.35"))
        reason = (
            f"Only {sample_active_days} active day(s) recorded before {ref_date.isoformat()}; "
            "using wide sparse-history fallback."
        )
        warnings.append(reason)
        return _build_response(
            worker_id=worker_id,
            mode=mode,
            status="sparse_fallback",
            horizon_days=horizon_days,
            currency=expected_currency,
            ref_date=ref_date,
            model_name="sparse_fallback",
            snapshot_hash=snapshot_hash,
            sample_active_days=sample_active_days,
            sample_calendar_days=sample_calendar_days,
            missing_days_count=missing_days_count,
            irregular_schedule=irregular_schedule,
            daily_income_fn=lambda _d: (daily_low, daily_exp, daily_high),
            work_expense_band=work_expense_band,
            settlements_by_date=settlements_by_date,
            obligations_by_date=obligations_by_date,
            model_disabled_reason=reason,
            comparisons=[],
            warnings=warnings,
        )

    cal_values = [daily_income.get(d, Decimal("0.00")) for d in calendar_dates]
    warmup = min(max(3, sample_calendar_days // 3), 7)

    candidate_names = ["naive_median", "weekday_median", "exponential_smoothing"]
    if sample_calendar_days >= 14:
        candidate_names.append("seasonal_weekday_blend")

    comparisons = [
        _walk_forward_backtest(
            model_name=name,
            dates=calendar_dates,
            values=cal_values,
            warmup=warmup,
        )
        for name in candidate_names
    ]

    # Pick lowest MAE (tie-breaker keeps simpler baseline first)
    best_idx = min(range(len(comparisons)), key=lambda i: comparisons[i].mae)
    best = comparisons[best_idx]

    mean_cal = (
        sum(cal_values, Decimal("0.00")) / Decimal(len(cal_values))
        if cal_values
        else Decimal("0.00")
    )
    inadequate_reason: str | None = None
    if best.eval_points < 3:
        inadequate_reason = (
            f"Only {best.eval_points} backtest point(s) available; minimum 3 required to validate a model."
        )
    elif mean_cal <= Decimal("0.00"):
        inadequate_reason = "No positive historical earnings recorded in window; forecasting model disabled."
    elif (
        best.mae > mean_cal * Decimal("0.90")
        and best.interval_coverage_pct < Decimal("40.00")
    ) or best.interval_coverage_pct < Decimal("25.00"):
        inadequate_reason = (
            f"Backtest quality inadequate (best MAE ₹{best.mae} vs mean ₹{quantize_money(mean_cal)}, "
            f"coverage {best.interval_coverage_pct}%); parametric model disabled."
        )

    if inadequate_reason is not None:
        active_vals = [daily_income[d] for d in active_dates]
        emp_low = Decimal("0.00")
        emp_exp = _decimal_median(cal_values)
        emp_high = max(active_vals) if active_vals else Decimal("0.00")
        warnings.append(inadequate_reason)
        return _build_response(
            worker_id=worker_id,
            mode=mode,
            status="disabled_inadequate_quality",
            horizon_days=horizon_days,
            currency=expected_currency,
            ref_date=ref_date,
            model_name="disabled_inadequate_quality",
            snapshot_hash=snapshot_hash,
            sample_active_days=sample_active_days,
            sample_calendar_days=sample_calendar_days,
            missing_days_count=missing_days_count,
            irregular_schedule=irregular_schedule,
            daily_income_fn=lambda _d: (quantize_money(emp_low), quantize_money(emp_exp), quantize_money(emp_high)),
            work_expense_band=work_expense_band,
            settlements_by_date=settlements_by_date,
            obligations_by_date=obligations_by_date,
            model_disabled_reason=inadequate_reason,
            comparisons=comparisons,
            warnings=warnings,
        )

    comparisons[best_idx] = comparisons[best_idx].model_copy(update={"selected": True})
    selected_name = best.model_name

    return _build_response(
        worker_id=worker_id,
        mode=mode,
        status="ready",
        horizon_days=horizon_days,
        currency=expected_currency,
        ref_date=ref_date,
        model_name=selected_name,
        snapshot_hash=snapshot_hash,
        sample_active_days=sample_active_days,
        sample_calendar_days=sample_calendar_days,
        missing_days_count=missing_days_count,
        irregular_schedule=irregular_schedule,
        daily_income_fn=lambda d: _predict_model_step(
            model_name=selected_name,
            prior_dates=calendar_dates,
            prior_values=cal_values,
            target_date=d,
        ),
        work_expense_band=work_expense_band,
        settlements_by_date=settlements_by_date,
        obligations_by_date=obligations_by_date,
        model_disabled_reason=None,
        comparisons=comparisons,
        warnings=warnings,
    )


def _build_response(
    *,
    worker_id: uuid.UUID,
    mode: str,
    status: str,
    horizon_days: int,
    currency: str,
    ref_date: date,
    model_name: str,
    snapshot_hash: str,
    sample_active_days: int,
    sample_calendar_days: int,
    missing_days_count: int,
    irregular_schedule: bool,
    daily_income_fn,
    work_expense_band: ForecastBand,
    settlements_by_date: dict[date, Decimal],
    obligations_by_date: dict[date, Decimal],
    model_disabled_reason: str | None,
    comparisons: list[ForecastModelMetric],
    warnings: list[str],
) -> ForecastResponse:
    breakdown: list[ForecastDayEstimate] = []
    tot_low = Decimal("0.00")
    tot_exp = Decimal("0.00")
    tot_high = Decimal("0.00")

    for day_offset in range(1, horizon_days + 1):
        d = ref_date + timedelta(days=day_offset)
        low, exp, high = daily_income_fn(d)
        tot_low += low
        tot_exp += exp
        tot_high += high
        breakdown.append(
            ForecastDayEstimate(
                date=d,
                weekday=d.strftime("%a"),
                income_low=low,
                income_expected=exp,
                income_high=high,
                work_expense_low=work_expense_band.daily_low,
                work_expense_expected=work_expense_band.daily_expected,
                work_expense_high=work_expense_band.daily_high,
                pending_settlement_inflow=quantize_money(settlements_by_date.get(d, Decimal("0.00"))),
                scheduled_obligation_outflow=quantize_money(obligations_by_date.get(d, Decimal("0.00"))),
            )
        )

    h = Decimal(horizon_days)
    income_band = ForecastBand(
        daily_low=quantize_money(tot_low / h),
        daily_expected=quantize_money(tot_exp / h),
        daily_high=quantize_money(tot_high / h),
        horizon_low=quantize_money(tot_low),
        horizon_expected=quantize_money(tot_exp),
        horizon_high=quantize_money(tot_high),
    )

    pending_total = quantize_money(sum(settlements_by_date.values(), Decimal("0.00")))
    obligations_total = quantize_money(sum(obligations_by_date.values(), Decimal("0.00")))

    return ForecastResponse(
        worker_id=worker_id,
        mode=mode,
        status=status,
        horizon_days=horizon_days,
        currency=currency,
        as_of_date=ref_date,
        model_name=model_name,
        model_version=MODEL_VERSION,
        data_snapshot_hash=snapshot_hash,
        sample_active_days=sample_active_days,
        sample_calendar_days=sample_calendar_days,
        missing_days_count=missing_days_count,
        irregular_schedule=irregular_schedule,
        income_band=income_band,
        work_expense_band=work_expense_band,
        pending_settlements_total=pending_total,
        scheduled_obligations_total=obligations_total,
        model_disabled_reason=model_disabled_reason,
        baseline_comparisons=comparisons,
        daily_breakdown=breakdown,
        warnings=warnings,
        disclaimer=FORECAST_DISCLAIMER,
    )
