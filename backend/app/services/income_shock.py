"""Deterministic rule-based Income Shock Radar (Sections 7.3, 13.5, 18)."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import FinancialAlert
from app.schemas.intelligence import (
    AffectedObligationSummary,
    IncomeShockAnalysisOut,
)
from app.services.audit import record_audit_event
from app.services.financial_engine import FinancialCalculationError, quantize_money


@dataclass(frozen=True)
class DailyEarningPoint:
    earned_date: date
    net_of_deductions_amount: Decimal
    currency: str


@dataclass(frozen=True)
class ShockObligationPoint:
    id: uuid.UUID
    title: str
    category: str
    amount: Decimal
    currency: str
    due_date: date
    is_essential: bool
    status: str


def evaluate_income_shock(
    *,
    worker_id: uuid.UUID,
    earnings: list[DailyEarningPoint],
    obligations: list[ShockObligationPoint],
    as_of_date: date | None = None,
    recent_days: int = 7,
    baseline_days: int = 21,
    drop_threshold_pct: Decimal = Decimal("25.00"),
    min_baseline_active_days: int = 5,
    min_recent_active_days: int = 3,
    obligation_horizon_days: int = 14,
    currency: str = "INR",
    is_synthetic_profile: bool = False,
    total_reserve_saved: Decimal = Decimal("0.00"),
) -> IncomeShockAnalysisOut:
    """Compare recent active-day earnings against the worker's prior baseline."""
    expected_currency = currency.strip().upper()
    as_of = as_of_date or date.today()

    recent_start = as_of - timedelta(days=recent_days - 1)
    recent_end = as_of
    baseline_end = recent_start - timedelta(days=1)
    baseline_start = baseline_end - timedelta(days=baseline_days - 1)

    baseline_period_label = f"{baseline_start.isoformat()} to {baseline_end.isoformat()}"
    comparison_period_label = f"{recent_start.isoformat()} to {recent_end.isoformat()}"

    baseline_daily: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    recent_daily: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))

    for item in earnings:
        item_curr = item.currency.strip().upper()
        if item_curr != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch: expected {expected_currency}, found {item_curr}"
            )
        if item.net_of_deductions_amount < Decimal("0.00"):
            raise FinancialCalculationError("Earning amount cannot be negative")

        if baseline_start <= item.earned_date <= baseline_end:
            baseline_daily[item.earned_date] += item.net_of_deductions_amount
        elif recent_start <= item.earned_date <= recent_end:
            recent_daily[item.earned_date] += item.net_of_deductions_amount

    baseline_active_days = len(baseline_daily)
    recent_active_days = len(recent_daily)
    baseline_total = sum(baseline_daily.values(), Decimal("0.00"))
    recent_total = sum(recent_daily.values(), Decimal("0.00"))

    horizon_end = as_of + timedelta(days=obligation_horizon_days)
    affected_obligations: list[AffectedObligationSummary] = []
    upcoming_essential_total = Decimal("0.00")

    for ob in sorted(obligations, key=lambda o: o.due_date):
        if ob.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch in obligations: expected {expected_currency}, found {ob.currency}"
            )
        if ob.status in {"upcoming", "overdue"} and ob.is_essential and ob.due_date <= horizon_end:
            upcoming_essential_total += ob.amount
            affected_obligations.append(
                AffectedObligationSummary(
                    id=ob.id,
                    title=ob.title,
                    category=ob.category,
                    amount=quantize_money(ob.amount),
                    due_date=ob.due_date,
                    is_essential=ob.is_essential,
                )
            )

    assumptions = [
        f"Baseline window: {baseline_period_label} ({baseline_days} calendar days; {baseline_active_days} active earning days).",
        f"Recent comparison window: {comparison_period_label} ({recent_days} calendar days; {recent_active_days} active earning days).",
        "Daily averages are computed per active earning day after platform deductions.",
        f"Requires at least {min_baseline_active_days} active baseline days and {min_recent_active_days} active recent days before flagging a drop.",
        "This indicator highlights a change in recorded patterns; it does not predict future income with certainty.",
    ]

    reserve_saved = quantize_money(max(Decimal("0.00"), total_reserve_saved))
    if upcoming_essential_total <= Decimal("0.00"):
        protection_status = "covered_buffer" if reserve_saved > Decimal("0.00") else "unassessed"
    elif reserve_saved >= upcoming_essential_total:
        protection_status = "reserve_covers_essential"
    elif reserve_saved > Decimal("0.00"):
        protection_status = "partial_reserve"
    else:
        protection_status = "no_reserve_buffer"

    if (
        baseline_active_days < min_baseline_active_days
        or recent_active_days < min_recent_active_days
        or baseline_total <= Decimal("0.00")
    ):
        return IncomeShockAnalysisOut(
            worker_id=worker_id,
            currency=expected_currency,
            status="insufficient_data",
            data_sufficient=False,
            alert_triggered=False,
            severity=None,
            baseline_period=baseline_period_label,
            comparison_period=comparison_period_label,
            baseline_active_days=baseline_active_days,
            recent_active_days=recent_active_days,
            baseline_total=quantize_money(baseline_total),
            recent_total=quantize_money(recent_total),
            baseline_daily_avg=None,
            recent_daily_avg=None,
            percentage_change=None,
            drop_threshold_pct=quantize_money(drop_threshold_pct),
            affected_obligations=affected_obligations,
            upcoming_essential_total=quantize_money(upcoming_essential_total),
            explanation=(
                f"Not enough earnings history to evaluate an income change reliably "
                f"({baseline_active_days}/{min_baseline_active_days} baseline days and "
                f"{recent_active_days}/{min_recent_active_days} recent days recorded). "
                "Add more earnings records before relying on trend alerts."
            ),
            assumptions=assumptions,
            is_synthetic_profile=is_synthetic_profile,
            protection_status=protection_status,
        )

    baseline_daily_avg = quantize_money(baseline_total / Decimal(baseline_active_days))
    recent_daily_avg = quantize_money(recent_total / Decimal(recent_active_days))
    pct_change = quantize_money(
        ((recent_daily_avg - baseline_daily_avg) / baseline_daily_avg) * Decimal("100.00")
    )

    # Compute weekday (Mon-Fri) vs weekend (Sat-Sun) pattern context (Section 7.3)
    pattern_parts: list[str] = []
    base_wkdays = [v for d, v in baseline_daily.items() if d.weekday() < 5]
    rec_wkdays = [v for d, v in recent_daily.items() if d.weekday() < 5]
    if base_wkdays and rec_wkdays:
        bw_avg = quantize_money(sum(base_wkdays, Decimal("0.00")) / Decimal(len(base_wkdays)))
        rw_avg = quantize_money(sum(rec_wkdays, Decimal("0.00")) / Decimal(len(rec_wkdays)))
        if bw_avg > Decimal("0.00"):
            w_chg = quantize_money(((rw_avg - bw_avg) / bw_avg) * Decimal("100.00"))
            pattern_parts.append(f"Weekdays: ₹{bw_avg} → ₹{rw_avg}/day ({w_chg:+}%)")

    base_wkends = [v for d, v in baseline_daily.items() if d.weekday() >= 5]
    rec_wkends = [v for d, v in recent_daily.items() if d.weekday() >= 5]
    if base_wkends and rec_wkends:
        be_avg = quantize_money(sum(base_wkends, Decimal("0.00")) / Decimal(len(base_wkends)))
        re_avg = quantize_money(sum(rec_wkends, Decimal("0.00")) / Decimal(len(rec_wkends)))
        if be_avg > Decimal("0.00"):
            e_chg = quantize_money(((re_avg - be_avg) / be_avg) * Decimal("100.00"))
            pattern_parts.append(f"Weekends: ₹{be_avg} → ₹{re_avg}/day ({e_chg:+}%)")

    weekly_pattern_note = " · ".join(pattern_parts) if pattern_parts else None

    alert_triggered = pct_change <= -drop_threshold_pct
    if not alert_triggered:
        return IncomeShockAnalysisOut(
            worker_id=worker_id,
            currency=expected_currency,
            status="stable",
            data_sufficient=True,
            alert_triggered=False,
            severity=None,
            baseline_period=baseline_period_label,
            comparison_period=comparison_period_label,
            baseline_active_days=baseline_active_days,
            recent_active_days=recent_active_days,
            baseline_total=quantize_money(baseline_total),
            recent_total=quantize_money(recent_total),
            baseline_daily_avg=baseline_daily_avg,
            recent_daily_avg=recent_daily_avg,
            percentage_change=pct_change,
            drop_threshold_pct=quantize_money(drop_threshold_pct),
            affected_obligations=affected_obligations,
            upcoming_essential_total=quantize_money(upcoming_essential_total),
            explanation=(
                f"Recent average daily earnings ({recent_daily_avg} {expected_currency}/day) "
                f"are within your configured {quantize_money(drop_threshold_pct)}% threshold compared "
                f"to your prior baseline ({baseline_daily_avg} {expected_currency}/day, change: {pct_change:+}%)."
            ),
            weekly_pattern_note=weekly_pattern_note,
            assumptions=assumptions,
            is_synthetic_profile=is_synthetic_profile,
            protection_status=protection_status,
        )

    drop_magnitude = abs(pct_change)
    severity = (
        "high"
        if drop_magnitude >= Decimal("35.00") or upcoming_essential_total > recent_total
        else "medium"
    )

    obligations_clause = (
        f" You have {len(affected_obligations)} upcoming essential commitment(s) totalling "
        f"{quantize_money(upcoming_essential_total)} {expected_currency} due within {obligation_horizon_days} days, "
        "so available funds could face pressure if lower earnings continue."
        if affected_obligations
        else " No upcoming essential obligations are recorded in the next 14 days."
    )
    explanation = (
        f"Your recent average daily earnings ({recent_daily_avg} {expected_currency}/day) are "
        f"{drop_magnitude}% below your previous baseline ({baseline_daily_avg} {expected_currency}/day)."
        f"{obligations_clause} Test a lower-income scenario in the What-If simulator to check your buffer."
    )

    return IncomeShockAnalysisOut(
        worker_id=worker_id,
        currency=expected_currency,
        status="alert_triggered",
        data_sufficient=True,
        alert_triggered=True,
        severity=severity,
        baseline_period=baseline_period_label,
        comparison_period=comparison_period_label,
        baseline_active_days=baseline_active_days,
        recent_active_days=recent_active_days,
        baseline_total=quantize_money(baseline_total),
        recent_total=quantize_money(recent_total),
        baseline_daily_avg=baseline_daily_avg,
        recent_daily_avg=recent_daily_avg,
        percentage_change=pct_change,
        drop_threshold_pct=quantize_money(drop_threshold_pct),
        affected_obligations=affected_obligations,
        upcoming_essential_total=quantize_money(upcoming_essential_total),
        explanation=explanation,
        weekly_pattern_note=weekly_pattern_note,
        assumptions=assumptions,
        is_synthetic_profile=is_synthetic_profile,
        protection_status=protection_status,
    )


def persist_shock_alert_if_needed(
    db: Session,
    *,
    analysis: IncomeShockAnalysisOut,
) -> tuple[uuid.UUID | None, str | None]:
    """Persist an explainable alert record without creating duplicates for identical windows."""
    if not analysis.alert_triggered or analysis.percentage_change is None:
        return None, None
    assert analysis.baseline_daily_avg is not None
    assert analysis.recent_daily_avg is not None

    existing = db.scalar(
        select(FinancialAlert).where(
            FinancialAlert.worker_id == analysis.worker_id,
            FinancialAlert.alert_type == "income_shock",
            FinancialAlert.baseline_period == analysis.baseline_period,
            FinancialAlert.comparison_period == analysis.comparison_period,
        )
    )
    if existing is not None:
        return existing.id, existing.status

    alert = FinancialAlert(
        worker_id=analysis.worker_id,
        alert_type="income_shock",
        severity=analysis.severity or "medium",
        baseline_period=analysis.baseline_period,
        comparison_period=analysis.comparison_period,
        baseline_value=analysis.baseline_daily_avg,
        recent_value=analysis.recent_daily_avg,
        percentage_change=analysis.percentage_change,
        evidence_json={
            "baseline_active_days": analysis.baseline_active_days,
            "recent_active_days": analysis.recent_active_days,
            "baseline_total": str(analysis.baseline_total),
            "recent_total": str(analysis.recent_total),
            "upcoming_essential_total": str(analysis.upcoming_essential_total),
            "affected_obligation_ids": [str(o.id) for o in analysis.affected_obligations],
            "drop_threshold_pct": str(analysis.drop_threshold_pct),
            "weekly_pattern_note": analysis.weekly_pattern_note,
        },
        explanation=analysis.explanation,
        status="active",
    )
    db.add(alert)
    db.flush()

    record_audit_event(
        db,
        worker_id=analysis.worker_id,
        actor_type="system",
        event_type="income_shock_alert_created",
        resource_type="financial_alert",
        resource_id=str(alert.id),
        event_metadata={
            "percentage_change": str(analysis.percentage_change),
            "severity": alert.severity,
        },
    )
    db.commit()
    return alert.id, alert.status
