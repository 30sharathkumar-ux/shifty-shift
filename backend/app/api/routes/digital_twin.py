"""Personal Financial Digital Twin API endpoint (30-day timeline & range forecast)."""

from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.ledger import PlatformSettlement
from app.models.tables import Earning, Expense, Obligation, SavingsGoal, Worker
from app.schemas.intelligence import DigitalTwinRequest, DigitalTwinResponse
from app.services import reconciliation, settlements
from app.services.digital_twin import (
    TwinEarningPoint,
    TwinExpensePoint,
    simulate_digital_twin,
)
from app.services.financial_engine import DetailedObligationInput, FinancialCalculationError
from app.services.forecasting import PendingSettlementPoint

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
    settlement_rows = db.scalars(
        select(PlatformSettlement).where(PlatformSettlement.worker_id == current_worker.id)
    ).all()
    reserve_rows = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()
    pairs = reconciliation.allocations(db, current_worker.id) if settlement_rows else {}
    pending_settlements = []
    for s in settlement_rows:
        item = settlements.view(db, current_worker, s, pairs)
        remaining = Decimal(item.difference)
        if remaining > Decimal("0.00") and item.status in {"pending", "partially_received", "overdue"}:
            pending_settlements.append(
                PendingSettlementPoint(
                    due_date=item.due_date,
                    remaining_expected=remaining,
                    currency="INR",
                )
            )
    reserve_saved = sum(
        (r.current_amount for r in reserve_rows if r.currency == req.currency),
        Decimal("0.00"),
    )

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
            pending_settlements=pending_settlements,
            protection_reserve_available=reserve_saved,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
