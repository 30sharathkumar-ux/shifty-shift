"""Proactive Daily Financial Briefing & Durable Notification Preferences endpoints (Phase 26)."""

import os

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, Expense, Obligation, SavingsGoal, Worker
from app.schemas.intelligence import DailyBriefingResponse
from app.schemas.notifications import (
    NotificationPreferencesIn,
    NotificationPreferencesOut,
    SchedulerSweepSummary,
    WorkerNotificationOut,
)
from app.services.notifications import (
    dispatch_durable_briefing_sweep,
    get_or_default_preferences,
    list_worker_notifications,
    update_preferences,
)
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


@router.get("/preferences", response_model=NotificationPreferencesOut)
def get_notification_preferences(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> NotificationPreferencesOut:
    """Return worker notification quiet hours, categories, channel, and privacy defaults."""
    return get_or_default_preferences(db, worker_id=current_worker.id)


@router.put("/preferences", response_model=NotificationPreferencesOut)
def save_notification_preferences(
    payload: NotificationPreferencesIn,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> NotificationPreferencesOut:
    """Update quiet hours, opt-out, category filter, channel, and lock-screen privacy."""
    return update_preferences(db, worker=current_worker, payload=payload)


@router.get("/notifications", response_model=list[WorkerNotificationOut])
def read_worker_notifications(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[WorkerNotificationOut]:
    """List worker-scoped idempotent notifications."""
    return list_worker_notifications(db, worker_id=current_worker.id)


@router.post("/sweep", response_model=SchedulerSweepSummary)
def trigger_worker_briefing_sweep(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SchedulerSweepSummary:
    """Run leased durable notification sweep scoped to the signed-in worker."""
    return dispatch_durable_briefing_sweep(
        db,
        owner_id=f"api-trigger-{os.getpid()}",
        worker_id_filter=current_worker.id,
    )
