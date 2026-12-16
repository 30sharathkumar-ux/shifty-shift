"""Phase 15 Income and Expense Forecasting API routes."""

from datetime import date
from decimal import Decimal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.ledger import ForecastRun, PlatformSettlement
from app.models.tables import Earning, Expense, Obligation, Worker, utcnow
from app.schemas.forecasts import (
    ForecastOverviewResponse,
    ForecastRequest,
    ForecastResponse,
    ForecastRunSummary,
)
from app.services import reconciliation, settlements
from app.services.financial_engine import DetailedObligationInput, FinancialCalculationError
from app.services.forecasting import (
    ForecastEarningPoint,
    ForecastExpensePoint,
    PendingSettlementPoint,
    generate_forecast,
)

router = APIRouter(prefix="/forecasts", tags=["forecasts"])


def _load_worker_inputs(
    db: Session,
    worker: Worker,
) -> tuple[
    list[ForecastEarningPoint],
    list[ForecastExpensePoint],
    list[PendingSettlementPoint],
    list[DetailedObligationInput],
]:
    earning_rows = db.scalars(select(Earning).where(Earning.worker_id == worker.id)).all()
    expense_rows = db.scalars(select(Expense).where(Expense.worker_id == worker.id)).all()
    obligation_rows = db.scalars(select(Obligation).where(Obligation.worker_id == worker.id)).all()
    settlement_rows = db.scalars(
        select(PlatformSettlement).where(PlatformSettlement.worker_id == worker.id)
    ).all()

    earnings = [
        ForecastEarningPoint(
            earned_date=e.earned_at.date(),
            net_of_deductions=max(
                Decimal("0.00"),
                e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
            ),
            currency=e.currency,
        )
        for e in earning_rows
    ]
    expenses = [
        ForecastExpensePoint(
            spent_date=x.spent_at.date(),
            amount=x.amount,
            expense_type=x.expense_type,
            currency=x.currency,
        )
        for x in expense_rows
    ]
    pairs = reconciliation.allocations(db, worker.id) if settlement_rows else {}
    pending_settlements = []
    for s in settlement_rows:
        item = settlements.view(db, worker, s, pairs)
        remaining = Decimal(item.difference)
        if remaining > Decimal("0.00") and item.status in {"pending", "partially_received", "overdue"}:
            pending_settlements.append(
                PendingSettlementPoint(
                    due_date=item.due_date,
                    remaining_expected=remaining,
                    currency="INR",
                )
            )
    obligations = [
        DetailedObligationInput(
            title=o.title,
            category=o.category,
            amount=o.amount,
            currency=o.currency,
            due_date=o.due_date,
            is_essential=o.is_essential,
            status=o.status,
        )
        for o in obligation_rows
    ]
    return earnings, expenses, pending_settlements, obligations


@router.get("", response_model=ForecastOverviewResponse)
def get_forecast_overview(
    horizon_days: int = Query(default=14, ge=1, le=60),
    currency: str = Query(default="INR", min_length=3, max_length=3),
    as_of_date: date | None = Query(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ForecastOverviewResponse:
    """Compute a bounded income/expense forecast preview and return recent persisted runs."""
    earnings, expenses, settlements, obligations = _load_worker_inputs(db, current_worker)
    try:
        preview = generate_forecast(
            worker_id=current_worker.id,
            is_synthetic=current_worker.is_synthetic,
            horizon_days=horizon_days,
            currency=currency,
            earnings=earnings,
            expenses=expenses,
            pending_settlements=settlements,
            obligations=obligations,
            as_of_date=as_of_date,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    runs = db.scalars(
        select(ForecastRun)
        .where(ForecastRun.worker_id == current_worker.id)
        .order_by(ForecastRun.created_at.desc())
        .limit(10)
    ).all()
    return ForecastOverviewResponse(
        preview=preview,
        recent_runs=[ForecastRunSummary.model_validate(r) for r in runs],
    )


@router.post("", response_model=ForecastResponse, status_code=status.HTTP_201_CREATED)
def create_forecast_run(
    payload: ForecastRequest | None = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    """Compute and persist a versioned income and expense forecast snapshot."""
    req = payload or ForecastRequest()
    earnings, expenses, settlements, obligations = _load_worker_inputs(db, current_worker)
    try:
        result = generate_forecast(
            worker_id=current_worker.id,
            is_synthetic=current_worker.is_synthetic,
            horizon_days=req.horizon_days,
            currency=req.currency,
            earnings=earnings,
            expenses=expenses,
            pending_settlements=settlements,
            obligations=obligations,
            as_of_date=req.as_of_date,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    now = utcnow()
    run_id = uuid.uuid4()
    persisted = result.model_copy(update={"run_id": run_id, "created_at": now})
    row = ForecastRun(
        id=run_id,
        worker_id=current_worker.id,
        horizon_days=persisted.horizon_days,
        currency=persisted.currency,
        as_of_date=persisted.as_of_date,
        model_name=persisted.model_name,
        model_version=persisted.model_version,
        data_snapshot_hash=persisted.data_snapshot_hash,
        status=persisted.status,
        sample_active_days=persisted.sample_active_days,
        sample_calendar_days=persisted.sample_calendar_days,
        result_json=persisted.model_dump(mode="json"),
        created_at=now,
    )
    db.add(row)
    db.commit()
    return persisted


@router.get("/{run_id}", response_model=ForecastResponse)
def get_forecast_run(
    run_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ForecastResponse:
    """Retrieve a persisted forecast run scoped strictly to the signed-in worker."""
    row = db.scalar(
        select(ForecastRun).where(
            ForecastRun.id == run_id,
            ForecastRun.worker_id == current_worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Forecast run not found")
    return ForecastResponse.model_validate(row.result_json)
