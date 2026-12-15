"""Proactive Daily Financial Briefing endpoint."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, Expense, Obligation, SavingsGoal, Worker
from app.schemas.intelligence import DailyBriefingResponse
from app.services.proactive_briefing import generate_daily_briefing

router = APIRouter(prefix="/briefing", tags=["proactive-briefing"])


@router.get("/daily", response_model=DailyBriefingResponse)
def get_daily_briefing(
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> DailyBriefingResponse:
    """Return proactive daily briefing covering fuel spikes, upcoming bills, shock, and reserve."""
    earnings = db.scalars(select(Earning).where(Earning.worker_id == current_worker.id)).all()
    expenses = db.scalars(select(Expense).where(Expense.worker_id == current_worker.id)).all()
    obligations = db.scalars(
        select(Obligation).where(Obligation.worker_id == current_worker.id)
    ).all()
    reserves = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()

    return generate_daily_briefing(
        worker=current_worker,
        earnings=list(earnings),
        expenses=list(expenses),
        obligations=list(obligations),
        reserves=list(reserves),
        currency=currency,
    )
