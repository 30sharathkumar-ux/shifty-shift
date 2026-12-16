"""Phase 20 Adaptive Savings and Financial Runway API endpoints."""

from decimal import Decimal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, Expense, Obligation, SavingsGoal, Worker
from app.schemas.savings import SavingsRunwayOut, SavingsRunwayPlanRequest
from app.services.forecasting import ForecastEarningPoint, ForecastExpensePoint
from app.services.savings_runway import compute_savings_runway

router = APIRouter(prefix="/savings", tags=["savings"])


def _run_for_worker(db: Session, worker: Worker, req: SavingsRunwayPlanRequest) -> SavingsRunwayOut:
    reserves = db.scalars(select(SavingsGoal).where(SavingsGoal.worker_id == worker.id)).all()
    expenses = db.scalars(select(Expense).where(Expense.worker_id == worker.id)).all()
    obligations = db.scalars(select(Obligation).where(Obligation.worker_id == worker.id)).all()
    earnings = db.scalars(select(Earning).where(Earning.worker_id == worker.id)).all()

    earning_pts = [
        ForecastEarningPoint(
            earned_date=e.earned_at.date(),
            net_of_deductions=max(
                Decimal("0.00"),
                e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
            ),
            currency=e.currency,
        )
        for e in earnings
    ]
    expense_pts = [
        ForecastExpensePoint(
            spent_date=x.spent_at.date(),
            amount=x.amount,
            expense_type=x.expense_type,
            currency=x.currency,
        )
        for x in expenses
    ]
    return compute_savings_runway(
        worker_id=worker.id,
        is_synthetic=worker.is_synthetic,
        currency=req.currency,
        reserves=reserves,
        expenses=expenses,
        obligations=obligations,
        earnings_points=earning_pts,
        expense_points=expense_pts,
        req=req,
    )


@router.get("/runway", response_model=SavingsRunwayOut)
def get_savings_runway(
    currency: str = Query(default="INR", min_length=3, max_length=3),
    daily_essentials_override: Decimal | None = Query(default=None, ge=Decimal("0.00")),
    reserve_override: Decimal | None = Query(default=None, ge=Decimal("0.00")),
    target_runway_days: int = Query(default=14, ge=1, le=180),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SavingsRunwayOut:
    """Compute estimated reserve runway and adaptive weekly savings band."""
    req = SavingsRunwayPlanRequest(
        currency=currency,
        daily_essentials_override=daily_essentials_override,
        reserve_override=reserve_override,
        target_runway_days=target_runway_days,
    )
    return _run_for_worker(db, current_worker, req)


@router.post("/runway/plan", response_model=SavingsRunwayOut)
def plan_adaptive_savings_runway(
    payload: SavingsRunwayPlanRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SavingsRunwayOut:
    """Compare flexible goal targets or user-corrected outflows without executing transfers."""
    return _run_for_worker(db, current_worker, payload)
