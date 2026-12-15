"""Upcoming financial obligations and reserve target endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import Obligation, SavingsGoal, Worker
from app.schemas.obligation import (
    ObligationCreate,
    ObligationOut,
    ObligationUpdate,
    SavingsGoalCreate,
    SavingsGoalOut,
    SavingsGoalUpdate,
)
from app.services.audit import record_audit_event

router = APIRouter(tags=["planning"])


@router.get("/obligations", response_model=list[ObligationOut])
def list_obligations(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[ObligationOut]:
    """List upcoming and recorded obligations for the authenticated worker."""
    rows = db.scalars(
        select(Obligation)
        .where(Obligation.worker_id == current_worker.id)
        .order_by(Obligation.due_date.asc())
    ).all()
    return [ObligationOut.model_validate(r) for r in rows]


@router.post("/obligations", response_model=ObligationOut, status_code=status.HTTP_201_CREATED)
def create_obligation(
    payload: ObligationCreate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ObligationOut:
    """Add an upcoming rent, EMI, utility, or family commitment."""
    obligation = Obligation(
        worker_id=current_worker.id,
        title=payload.title.strip(),
        category=payload.category.value,
        amount=payload.amount,
        currency=payload.currency,
        due_date=payload.due_date,
        frequency=payload.frequency.value,
        is_essential=payload.is_essential,
        status=payload.status.value,
    )
    db.add(obligation)
    db.flush()

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="obligation_created",
        resource_type="obligation",
        resource_id=str(obligation.id),
    )
    db.commit()
    db.refresh(obligation)
    return ObligationOut.model_validate(obligation)


@router.patch("/obligations/{obligation_id}", response_model=ObligationOut)
def update_obligation(
    obligation_id: uuid.UUID,
    payload: ObligationUpdate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ObligationOut:
    """Update an obligation owned by the authenticated worker."""
    obligation = db.get(Obligation, obligation_id)
    if obligation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Obligation not found")
    ensure_worker_access(obligation.worker_id, current_worker)

    if payload.title is not None:
        obligation.title = payload.title.strip()
    if payload.category is not None:
        obligation.category = payload.category.value
    if payload.amount is not None:
        obligation.amount = payload.amount
    if payload.due_date is not None:
        obligation.due_date = payload.due_date
    if payload.frequency is not None:
        obligation.frequency = payload.frequency.value
    if payload.is_essential is not None:
        obligation.is_essential = payload.is_essential
    if payload.status is not None:
        obligation.status = payload.status.value

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="obligation_updated",
        resource_type="obligation",
        resource_id=str(obligation.id),
    )
    db.commit()
    db.refresh(obligation)
    return ObligationOut.model_validate(obligation)


@router.delete("/obligations/{obligation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_obligation(
    obligation_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> None:
    """Delete an obligation owned by the authenticated worker."""
    obligation = db.get(Obligation, obligation_id)
    if obligation is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Obligation not found")
    ensure_worker_access(obligation.worker_id, current_worker)

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="obligation_deleted",
        resource_type="obligation",
        resource_id=str(obligation.id),
    )
    db.delete(obligation)
    db.commit()


@router.get("/reserves", response_model=list[SavingsGoalOut])
def list_reserves(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[SavingsGoalOut]:
    """List emergency reserve goals for the authenticated worker."""
    rows = db.scalars(
        select(SavingsGoal)
        .where(SavingsGoal.worker_id == current_worker.id)
        .order_by(SavingsGoal.created_at.asc())
    ).all()
    return [SavingsGoalOut.model_validate(r) for r in rows]


@router.post("/reserves", response_model=SavingsGoalOut, status_code=status.HTTP_201_CREATED)
def create_reserve(
    payload: SavingsGoalCreate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SavingsGoalOut:
    """Create an emergency reserve or savings target."""
    goal = SavingsGoal(
        worker_id=current_worker.id,
        goal_name=payload.goal_name.strip(),
        target_amount=payload.target_amount,
        current_amount=payload.current_amount,
        currency=payload.currency,
        target_date=payload.target_date,
    )
    db.add(goal)
    db.flush()

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="reserve_goal_created",
        resource_type="savings_goal",
        resource_id=str(goal.id),
    )
    db.commit()
    db.refresh(goal)
    return SavingsGoalOut.model_validate(goal)


@router.patch("/reserves/{reserve_id}", response_model=SavingsGoalOut)
def update_reserve(
    reserve_id: uuid.UUID,
    payload: SavingsGoalUpdate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SavingsGoalOut:
    """Update a reserve target owned by the authenticated worker."""
    goal = db.get(SavingsGoal, reserve_id)
    if goal is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reserve goal not found")
    ensure_worker_access(goal.worker_id, current_worker)

    if payload.goal_name is not None:
        goal.goal_name = payload.goal_name.strip()
    if payload.target_amount is not None:
        goal.target_amount = payload.target_amount
    if payload.current_amount is not None:
        goal.current_amount = payload.current_amount
    if payload.target_date is not None:
        goal.target_date = payload.target_date

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="reserve_goal_updated",
        resource_type="savings_goal",
        resource_id=str(goal.id),
    )
    db.commit()
    db.refresh(goal)
    return SavingsGoalOut.model_validate(goal)
