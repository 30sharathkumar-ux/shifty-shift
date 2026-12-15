"""Personal Financial Digital Twin API endpoint (30-day timeline & range forecast)."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, Expense, Obligation, Worker
from app.schemas.intelligence import DigitalTwinRequest, DigitalTwinResponse
from app.services.digital_twin import (
    TwinEarningPoint,
    TwinExpensePoint,
    simulate_digital_twin,
)
from app.services.financial_engine import DetailedObligationInput, FinancialCalculationError

router = APIRouter(prefix="/digital-twin", tags=["digital-twin"])


@router.post("/simulate", response_model=DigitalTwinResponse)
def simulate_personal_digital_twin(
    payload: DigitalTwinRequest | None = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> DigitalTwinResponse:
    """Run a 30-day day-by-day digital twin simulation using worker history and assumptions."""
    req = payload or DigitalTwinRequest()

    earning_rows = db.scalars(
        select(Earning).where(Earning.worker_id == current_worker.id)
    ).all()
    expense_rows = db.scalars(
        select(Expense).where(Expense.worker_id == current_worker.id)
    ).all()
    obligation_rows = db.scalars(
        select(Obligation).where(Obligation.worker_id == current_worker.id)
    ).all()

    twin_earnings = [
        TwinEarningPoint(
            earned_date=e.earned_at.date(),
            net_of_deductions=max(
                Decimal("0.00"),
                e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
            ),
            currency=e.currency,
        )
        for e in earning_rows
    ]
    twin_expenses = [
        TwinExpensePoint(
            spent_date=x.spent_at.date(),
            category=x.category,
            amount=x.amount,
            expense_type=x.expense_type,
            currency=x.currency,
        )
        for x in expense_rows
    ]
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

    try:
        return simulate_digital_twin(
            worker_id=current_worker.id,
            request=req,
            earnings=twin_earnings,
            expenses=twin_expenses,
            obligations=obligations,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
