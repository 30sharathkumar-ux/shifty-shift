"""Deterministic financial summary, cash-flow, safe-to-spend, trends, and export endpoints."""

import csv
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
import io
from itertools import islice
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import and_, case, or_, select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.ledger import CanonicalTransaction as Transaction
from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.models.tables import Earning, Expense, Obligation, SavingsGoal, Worker
from app.schemas.common import DataProvenance
from app.schemas.financial_summary import (
    ActivityEntry,
    ActivityMetric,
    RecordedActivity,
    CashFlowEstimate,
    FinancialTrendsResponse,
    NetEarningsSummary,
    SafeToSpendRequest,
    SafeToSpendResponse,
    SummaryExportResponse,
)
from app.services.financial_engine import (
    ActivityPosting,
    activity_contributions,
    calculate_recorded_activity,
    quantize_money,
    DatedEarningInput,
    DatedExpenseInput,
    DetailedObligationInput,
    EarningRecordInput,
    ExpenseRecordInput,
    FinancialCalculationError,
    ObligationInput,
    ReserveInput,
    calculate_cash_flow_estimate,
    calculate_financial_trends,
    calculate_net_earnings_summary,
    calculate_safe_to_spend,
)

router = APIRouter(prefix="/summary", tags=["financial-summary"])


def activity_rows(db, worker, start_date, end_date, currency):
    # Earnings and expenses follow their local occurrence dates. Receipts follow
    # the arrival of cash even where the source has a different occurrence date.
    if start_date == date.min or end_date == date.max or not 0 <= (end_date - start_date).days <= 365:
        raise HTTPException(422, "Select an ordered period of at most 366 calendar days")
    first = utc(datetime.combine(start_date, time.min, KOLKATA))
    after = utc(datetime.combine(end_date + timedelta(days=1), time.min, KOLKATA))
    receipt = Transaction.economic_type == "payout_receipt"
    clock = case((receipt, Transaction.received_at), else_=Transaction.occurred_at)
    query = select(Transaction).where(
        Transaction.worker_id == worker.id, Transaction.currency == currency, Transaction.status == "posted",
        Transaction.provenance.not_in(("estimated", "hypothetical")),
        or_(
            and_(receipt, Transaction.received_at >= first, Transaction.received_at < after),
            and_(~receipt, Transaction.effective_date.between(start_date, end_date)),
        ),
    ).order_by(clock.desc(), Transaction.id).execution_options(yield_per=200)
    return db.scalars(query)


def activity_posting(row):
    return ActivityPosting(
        row.economic_type, row.direction, row.amount, row.currency, row.expense_type,
        row.deduction_amount, row.incentive_amount, row.tip_amount,
    )


ActivityCurrency = Annotated[str, Query(pattern=r"^[A-Za-z]{3}$")]


@router.get("/recorded-activity")
def recorded_activity(
    start_date: date, end_date: date,
    worker: Annotated[Worker, Depends(get_current_worker)], db: Annotated[Session, Depends(get_db)],
    currency: ActivityCurrency = "INR",
) -> RecordedActivity:
    currency = currency.upper()
    with activity_rows(db, worker, start_date, end_date, currency) as rows:
        return calculate_recorded_activity(
            (activity_posting(row) for row in rows), start_date=start_date, end_date=end_date, currency=currency,
        )


@router.get("/recorded-activity/transactions")
def activity_transactions(
    start_date: date, end_date: date, metric: ActivityMetric,
    worker: Annotated[Worker, Depends(get_current_worker)], db: Annotated[Session, Depends(get_db)],
    currency: ActivityCurrency = "INR", limit: Annotated[int, Query(ge=1, le=100)] = 25,
    offset: Annotated[int, Query(ge=0, le=100000)] = 0,
) -> list[ActivityEntry]:
    def contributions(rows):
        for row in rows:
            amount = activity_contributions(activity_posting(row)).get(metric)
            if amount is not None:
                day = utc(row.received_at).astimezone(KOLKATA).date() if row.economic_type == "payout_receipt" else row.effective_date
                yield ActivityEntry(transaction_id=row.id, date=day, economic_type=row.economic_type,
                                    category=row.category, contribution=quantize_money(amount))

    with activity_rows(db, worker, start_date, end_date, currency.upper()) as rows:
        return list(islice(contributions(rows), offset, offset + limit))


@router.get("/net-earnings", response_model=NetEarningsSummary)
def get_net_earnings_summary(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> NetEarningsSummary:
    """Compute deterministic gross-to-net work earnings for the authenticated worker."""
    earning_stmt = (
        select(Earning)
        .options(selectinload(Earning.source))
        .where(Earning.worker_id == current_worker.id)
    )
    if start_date is not None:
        earning_stmt = earning_stmt.where(Earning.earned_at >= start_date)
    if end_date is not None:
        earning_stmt = earning_stmt.where(Earning.earned_at <= end_date)
    earnings_rows = db.scalars(earning_stmt).all()

    expense_stmt = select(Expense).where(Expense.worker_id == current_worker.id)
    if start_date is not None:
        expense_stmt = expense_stmt.where(Expense.spent_at >= start_date)
    if end_date is not None:
        expense_stmt = expense_stmt.where(Expense.spent_at <= end_date)
    expense_rows = db.scalars(expense_stmt).all()

    obligation_rows = db.scalars(
        select(Obligation).where(Obligation.worker_id == current_worker.id)
    ).all()
    reserve_rows = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()

    earning_inputs = [
        EarningRecordInput(
            source_id=row.source_id,
            source_name=row.source.source_name,
            work_category=row.source.work_category,
            gross_amount=row.gross_amount,
            incentive_amount=row.incentive_amount,
            tip_amount=row.tip_amount,
            deduction_amount=row.deduction_amount,
            currency=row.currency,
            verification_status=row.verification_status,
            data_provenance=row.data_provenance,
        )
        for row in earnings_rows
    ]
    expense_inputs = [
        ExpenseRecordInput(
            category=row.category,
            amount=row.amount,
            currency=row.currency,
            expense_type=row.expense_type,
        )
        for row in expense_rows
    ]
    obligation_inputs = [
        ObligationInput(
            amount=row.amount,
            currency=row.currency,
            is_essential=row.is_essential,
            status=row.status,
        )
        for row in obligation_rows
    ]
    reserve_inputs = [
        ReserveInput(
            target_amount=row.target_amount,
            currency=row.currency,
        )
        for row in reserve_rows
    ]

    try:
        return calculate_net_earnings_summary(
            worker_id=current_worker.id,
            earnings=earning_inputs,
            expenses=expense_inputs,
            obligations=obligation_inputs,
            reserves=reserve_inputs,
            currency=currency,
            period_start=start_date,
            period_end=end_date,
            is_synthetic_profile=current_worker.is_synthetic,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


def _load_detailed_obligations(db: Session, worker_id) -> list[DetailedObligationInput]:
    rows = db.scalars(select(Obligation).where(Obligation.worker_id == worker_id)).all()
    return [
        DetailedObligationInput(
            title=r.title,
            category=r.category,
            amount=r.amount,
            currency=r.currency,
            due_date=r.due_date,
            is_essential=r.is_essential,
            status=r.status,
        )
        for r in rows
    ]


@router.get("/cash-flow", response_model=CashFlowEstimate)
def get_cash_flow_estimate(
    opening_available_funds: Decimal = Query(default=Decimal("0.00"), ge=Decimal("0.00")),
    expected_inflows: Decimal = Query(default=Decimal("0.00"), ge=Decimal("0.00")),
    inflow_provenance: DataProvenance = Query(default=DataProvenance.ESTIMATED),
    period_days: int = Query(default=7, ge=1, le=365),
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CashFlowEstimate:
    """Compute deterministic closing funds for a forecast window."""
    obligations = _load_detailed_obligations(db, current_worker.id)
    try:
        return calculate_cash_flow_estimate(
            worker_id=current_worker.id,
            opening_available_funds=opening_available_funds,
            expected_inflows=expected_inflows,
            inflow_provenance=inflow_provenance.value,
            obligations=obligations,
            period_days=period_days,
            currency=currency,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.post("/safe-to-spend", response_model=SafeToSpendResponse)
def compute_safe_to_spend(
    payload: SafeToSpendRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SafeToSpendResponse:
    """Compute deterministic safe-to-spend estimate with transparent breakdown."""
    obligations = _load_detailed_obligations(db, current_worker.id)
    reserve_rows = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()
    reserves = [
        ReserveInput(
            target_amount=r.target_amount,
            currency=r.currency,
            goal_name=r.goal_name,
        )
        for r in reserve_rows
    ]

    try:
        return calculate_safe_to_spend(
            worker_id=current_worker.id,
            available_funds=payload.available_funds,
            available_funds_provenance=payload.available_funds_provenance.value,
            expected_income=payload.expected_income,
            expected_income_provenance=payload.expected_income_provenance.value,
            obligations=obligations,
            reserves=reserves,
            chosen_reserve=payload.chosen_reserve,
            period_days=payload.period_days,
            currency=payload.currency,
            is_synthetic_profile=current_worker.is_synthetic,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("/trends", response_model=FinancialTrendsResponse)
def get_financial_trends(
    days: int = Query(default=21, ge=3, le=90),
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> FinancialTrendsResponse:
    """Return chronological active-day gross, work costs, and net earnings."""
    earning_rows = db.scalars(
        select(Earning).where(Earning.worker_id == current_worker.id)
    ).all()
    expense_rows = db.scalars(
        select(Expense).where(Expense.worker_id == current_worker.id)
    ).all()

    dated_earnings = [
        DatedEarningInput(
            earned_date=r.earned_at.date(),
            gross_amount=r.gross_amount,
            incentive_amount=r.incentive_amount,
            tip_amount=r.tip_amount,
            deduction_amount=r.deduction_amount,
            currency=r.currency,
        )
        for r in earning_rows
    ]
    dated_expenses = [
        DatedExpenseInput(
            spent_date=x.spent_at.date(),
            amount=x.amount,
            currency=x.currency,
            expense_type=x.expense_type,
        )
        for x in expense_rows
    ]
    try:
        return calculate_financial_trends(
            worker_id=current_worker.id,
            earnings=dated_earnings,
            expenses=dated_expenses,
            days=days,
            currency=currency,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc


@router.get("/export", response_model=SummaryExportResponse)
def export_financial_summary(
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SummaryExportResponse:
    """Build an exportable plain-text and CSV summary with explicit provenance."""
    summary = get_net_earnings_summary(
        start_date=None,
        end_date=None,
        currency=currency,
        current_worker=current_worker,
        db=db,
    )
    now = datetime.now(timezone.utc)
    worker_label = current_worker.name or current_worker.external_auth_id

    lines = [
        f"ShiftShield Earnings & Cost Summary — {worker_label}",
        f"Generated: {now.strftime('%Y-%m-%d %H:%M UTC')}",
        f"Profile Type: {'Synthetic Demo Data' if current_worker.is_synthetic else 'Worker-Entered / Imported Data'}",
        "",
        f"Gross Recorded Income: {summary.gross_recorded_income} {summary.currency}",
        f"Platform Deductions:   -{summary.platform_deductions} {summary.currency}",
        f"Recorded Work Costs:   -{summary.recorded_work_expenses} {summary.currency}",
        f"Net Work Earnings:     {summary.net_work_earnings} {summary.currency} ({summary.net_earnings_label})",
        "",
        f"Household Costs (Separate):       {summary.recorded_household_expenses} {summary.currency}",
        f"Upcoming Essential Obligations:   {summary.upcoming_essential_obligations} {summary.currency}",
        f"Emergency Reserve Target:         {summary.reserve_target_total} {summary.currency}",
        "",
        "Sources:",
    ]
    for src in summary.source_breakdown:
        prov_summary = ", ".join(f"{k}={v}" for k, v in src.provenance_counts.items())
        lines.append(
            f"- {src.source_name} ({src.work_category}): {src.gross_recorded_income} {summary.currency} "
            f"[entries: {src.record_count}; provenance: {prov_summary}]"
        )
    lines.append("")
    lines.append(f"Formula: {summary.formula_explanation}")
    lines.append("Note: Self-reported and imported totals are not a bank-verified or credit-certified statement.")

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Section", "Label", "Amount", "Currency", "Provenance_or_Note"])
    writer.writerow(["Summary", "Gross Recorded Income", str(summary.gross_recorded_income), summary.currency, "Combined sources"])
    writer.writerow(["Summary", "Platform Deductions", str(summary.platform_deductions), summary.currency, "Deducted"])
    writer.writerow(["Summary", "Recorded Work Expenses", str(summary.recorded_work_expenses), summary.currency, "work_related"])
    writer.writerow(["Summary", "Net Work Earnings", str(summary.net_work_earnings), summary.currency, summary.net_earnings_label])
    writer.writerow(["Separate", "Household Expenses", str(summary.recorded_household_expenses), summary.currency, "household"])
    writer.writerow(["Separate", "Upcoming Essential Obligations", str(summary.upcoming_essential_obligations), summary.currency, "upcoming essential"])
    for src in summary.source_breakdown:
        prov_summary = "; ".join(f"{k}:{v}" for k, v in src.provenance_counts.items())
        writer.writerow(["Source", src.source_name, str(src.gross_recorded_income), summary.currency, prov_summary])

    return SummaryExportResponse(
        worker_id=current_worker.id,
        worker_name=worker_label,
        generated_at=now,
        currency=summary.currency,
        is_synthetic_profile=current_worker.is_synthetic,
        plain_text_report="\n".join(lines),
        csv_report=buf.getvalue(),
        summary=summary,
    )
