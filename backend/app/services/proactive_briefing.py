"""Proactive Financial Intelligence, Daily Briefing, and APScheduler workflow (Sections 3 & 6)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import logging
import uuid

from apscheduler.schedulers.background import BackgroundScheduler

from app.models.tables import Earning, Expense, Obligation, SavingsGoal, Worker
from app.schemas.intelligence import DailyBriefingResponse, ProactiveInsight
from app.services.financial_engine import quantize_money
from app.services.income_shock import DailyEarningPoint, ShockObligationPoint, evaluate_income_shock

logger = logging.getLogger(__name__)


class BriefingSchedulerManager:
    """Manages periodic background intelligence checks using APScheduler."""

    def __init__(self) -> None:
        self._scheduler: BackgroundScheduler | None = None
        self.last_run_at: datetime | None = None

    def start(self, job_fn, ingestion_fn=None) -> None:
        if self._scheduler is not None and self._scheduler.running:
            return
        self._scheduler = BackgroundScheduler(timezone="UTC")
        self._scheduler.add_job(
            job_fn,
            "interval",
            minutes=60,
            id="shiftshield_hourly_briefing_check",
            replace_existing=True,
        )
        if ingestion_fn:
            self._scheduler.add_job(ingestion_fn, "interval", seconds=1, id="inbox",
                                    max_instances=1, coalesce=True)
        self._scheduler.start()

    def stop(self) -> None:
        if self._scheduler is not None:
            self._scheduler.shutdown(wait=False)
            self._scheduler = None

    @property
    def status_label(self) -> str:
        if self._scheduler is not None and self._scheduler.running:
            return "apscheduler_active_hourly"
        return "on_demand_ready"


scheduler_manager = BriefingSchedulerManager()


def generate_daily_briefing(
    *,
    worker: Worker,
    earnings: list[Earning],
    expenses: list[Expense],
    obligations: list[Obligation],
    reserves: list[SavingsGoal],
    as_of_date: date | None = None,
    currency: str = "INR",
) -> DailyBriefingResponse:
    """Build a proactive morning/evening financial briefing with fuel, shortfall, and reserve alerts."""
    today = as_of_date or date.today()
    recent_start = today - timedelta(days=6)
    baseline_start = recent_start - timedelta(days=21)
    baseline_end = recent_start - timedelta(days=1)

    recent_7d_income = Decimal("0.00")
    recent_7d_deductions = Decimal("0.00")
    for e in earnings:
        ed = e.earned_at.date()
        if recent_start <= ed <= today:
            recent_7d_income += e.gross_amount + e.incentive_amount + e.tip_amount
            recent_7d_deductions += e.deduction_amount

    recent_7d_work_exp = Decimal("0.00")
    recent_7d_fuel = Decimal("0.00")
    recent_fuel_days: set[date] = set()
    baseline_fuel = Decimal("0.00")
    baseline_fuel_days: set[date] = set()

    for x in expenses:
        sd = x.spent_at.date()
        is_fuel = any(k in x.category.lower() for k in ("fuel", "petrol", "diesel", "cng"))
        if recent_start <= sd <= today:
            if x.expense_type == "work_related":
                recent_7d_work_exp += x.amount
            if is_fuel:
                recent_7d_fuel += x.amount
                recent_fuel_days.add(sd)
        elif baseline_start <= sd <= baseline_end and is_fuel:
            baseline_fuel += x.amount
            baseline_fuel_days.add(sd)

    recent_7d_net = quantize_money(recent_7d_income - recent_7d_deductions - recent_7d_work_exp)

    horizon_days = worker.obligation_horizon_days or 14
    horizon_end = today + timedelta(days=horizon_days)
    upcoming_essential = Decimal("0.00")
    nearest_ob: Obligation | None = None
    for ob in sorted(obligations, key=lambda o: o.due_date):
        if ob.status in {"upcoming", "overdue"} and ob.is_essential and ob.due_date <= horizon_end:
            upcoming_essential += ob.amount
            if nearest_ob is None:
                nearest_ob = ob

    res_current = sum((r.current_amount for r in reserves), Decimal("0.00"))
    res_target = sum((r.target_amount for r in reserves), Decimal("0.00"))
    res_pct = (
        quantize_money(min(Decimal("100.00"), (res_current / res_target) * Decimal("100.00")))
        if res_target > Decimal("0.00")
        else Decimal("0.00")
    )

    insights: list[ProactiveInsight] = []

    # 1. Income Shock check
    shock = evaluate_income_shock(
        worker_id=worker.id,
        earnings=[
            DailyEarningPoint(
                earned_date=e.earned_at.date(),
                net_of_deductions_amount=max(
                    Decimal("0.00"),
                    e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
                ),
                currency=e.currency,
            )
            for e in earnings
        ],
        obligations=[
            ShockObligationPoint(
                id=o.id,
                title=o.title,
                category=o.category,
                amount=o.amount,
                currency=o.currency,
                due_date=o.due_date,
                is_essential=o.is_essential,
                status=o.status,
            )
            for o in obligations
        ],
        as_of_date=today,
        drop_threshold_pct=worker.shock_drop_threshold_pct or Decimal("25.00"),
        obligation_horizon_days=horizon_days,
        currency=currency,
        is_synthetic_profile=worker.is_synthetic,
    )
    if shock.alert_triggered and shock.percentage_change is not None:
        insights.append(
            ProactiveInsight(
                code="income_shock_alert",
                severity=shock.severity or "medium",
                title="Income pace dipped below your baseline",
                message=shock.explanation,
                metric_value=f"{shock.percentage_change}%",
            )
        )

    # 2. Fuel-cost spike or share alert
    if len(baseline_fuel_days) >= 2 and len(recent_fuel_days) >= 1 and baseline_fuel > Decimal("0.00"):
        base_fuel_avg = baseline_fuel / Decimal(len(baseline_fuel_days))
        rec_fuel_avg = recent_7d_fuel / Decimal(len(recent_fuel_days))
        fuel_chg = quantize_money(((rec_fuel_avg - base_fuel_avg) / base_fuel_avg) * Decimal("100.00"))
        if fuel_chg >= Decimal("25.00"):
            insights.append(
                ProactiveInsight(
                    code="fuel_cost_spike",
                    severity="medium",
                    title="Fuel spending rose noticeably",
                    message=(
                        f"Your fuel spend per active day increased by {fuel_chg}% "
                        f"(₹{quantize_money(base_fuel_avg)} → ₹{quantize_money(rec_fuel_avg)}). "
                        "Test a +15% fuel scenario in the 30-day Digital Twin."
                    ),
                    metric_value=f"+{fuel_chg}%",
                )
            )
    elif recent_7d_income > Decimal("0.00") and (recent_7d_fuel / recent_7d_income) >= Decimal("0.20"):
        fuel_share = quantize_money((recent_7d_fuel / recent_7d_income) * Decimal("100.00"))
        insights.append(
            ProactiveInsight(
                code="fuel_share_high",
                severity="info",
                title="Fuel took over 20% of this week's gross",
                message=(
                    f"You spent ₹{quantize_money(recent_7d_fuel)} on fuel ({fuel_share}% of your "
                    f"last 7-day gross earnings of ₹{quantize_money(recent_7d_income)})."
                ),
                metric_value=f"{fuel_share}%",
            )
        )

    # 3. Upcoming bill shortfall check
    if nearest_ob is not None:
        days_left = (nearest_ob.due_date - today).days
        if upcoming_essential > recent_7d_net:
            gap = quantize_money(upcoming_essential - max(Decimal("0.00"), recent_7d_net))
            insights.append(
                ProactiveInsight(
                    code="upcoming_bill_pressure",
                    severity="high",
                    title=f"{nearest_ob.title} due in {max(0, days_left)} day(s)",
                    message=(
                        f"Upcoming essential bills total ₹{quantize_money(upcoming_essential)} over the next "
                        f"{horizon_days} days, which is ₹{gap} above your last 7 days of net work earnings."
                    ),
                    metric_value=f"₹{quantize_money(upcoming_essential)}",
                )
            )
        else:
            insights.append(
                ProactiveInsight(
                    code="upcoming_bill_on_track",
                    severity="info",
                    title=f"Next essential bill: {nearest_ob.title} in {max(0, days_left)} day(s)",
                    message=(
                        f"Your recent 7-day net earnings (₹{recent_7d_net}) exceed upcoming essential bills "
                        f"(₹{quantize_money(upcoming_essential)})."
                    ),
                    metric_value=f"₹{quantize_money(nearest_ob.amount)}",
                )
            )

    # 4. Reserve progress
    if res_target > Decimal("0.00"):
        insights.append(
            ProactiveInsight(
                code="reserve_progress",
                severity="info",
                title="Emergency reserve progress",
                message=(
                    f"You have ₹{quantize_money(res_current)} saved toward your "
                    f"₹{quantize_money(res_target)} emergency target ({res_pct}%)."
                ),
                metric_value=f"{res_pct}%",
            )
        )

    headline = (
        f"7-day net earnings: ₹{recent_7d_net} · Upcoming essential bills: ₹{quantize_money(upcoming_essential)}"
    )

    return DailyBriefingResponse(
        worker_id=worker.id,
        worker_name=worker.name or worker.external_auth_id,
        generated_at=datetime.now(timezone.utc),
        currency=currency,
        headline=headline,
        recent_7d_net_earnings=recent_7d_net,
        recent_7d_fuel_spend=quantize_money(recent_7d_fuel),
        upcoming_14d_obligations=quantize_money(upcoming_essential),
        reserve_progress_pct=res_pct,
        reserve_current_total=quantize_money(res_current),
        reserve_target_total=quantize_money(res_target),
        insights=insights,
        scheduler_status=scheduler_manager.status_label,
        assumptions=[
            "Daily briefing summarizes recorded earnings, expenses, and upcoming bills in ShiftShield.",
            "Shortfall checks compare last 7 days of net work earnings against upcoming essential commitments.",
        ],
        is_synthetic_profile=worker.is_synthetic,
    )
