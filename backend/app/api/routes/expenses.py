"""Expense ledger endpoints preserving work vs household expense separation."""

from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import Expense, Worker
from app.schemas.common import ExpenseType
from app.schemas.expense import ExpenseCreate, ExpenseOut
from app.services.audit import record_audit_event
from app.services.ledger import IdempotencyKey, claim_operation, post_records, replay_record, void_record

router = APIRouter(prefix="/expenses", tags=["expenses"])


@router.get("", response_model=list[ExpenseOut])
def list_expenses(
    expense_type: ExpenseType | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[ExpenseOut]:
    """List expenses for the authenticated worker with optional type/date filtering."""
    stmt = select(Expense).where(Expense.worker_id == current_worker.id)
    if expense_type is not None:
        stmt = stmt.where(Expense.expense_type == expense_type.value)
    if start_date is not None:
        stmt = stmt.where(Expense.spent_at >= start_date)
    if end_date is not None:
        stmt = stmt.where(Expense.spent_at <= end_date)
    stmt = stmt.order_by(Expense.spent_at.desc())

    rows = db.scalars(stmt).all()
    return [ExpenseOut.model_validate(r) for r in rows]


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    idempotency_key: IdempotencyKey = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ExpenseOut:
    """Record a work-related, household, obligation, or other expense."""
    operation = claim_operation(db, current_worker.id, idempotency_key, payload)
    if operation and operation.result:
        return ExpenseOut.model_validate(replay_record(db, operation, Expense))
    expense = Expense(
        worker_id=current_worker.id,
        category=payload.category.strip(),
        amount=payload.amount,
        currency=payload.currency,
        expense_type=payload.expense_type.value,
        spent_at=payload.spent_at,
        source=payload.source.value,
        data_provenance=payload.data_provenance.value,
        description=payload.description,
    )
    post_records(db, current_worker, [expense])
    if operation:
        operation.result = {"id": str(expense.id)}

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="expense_recorded",
        resource_type="expense",
        resource_id=str(expense.id),
        event_metadata={
            "expense_type": expense.expense_type,
            "category": expense.category,
        },
    )
    db.commit()
    db.refresh(expense)
    return ExpenseOut.model_validate(expense)


@router.get("/{expense_id}", response_model=ExpenseOut)
def get_expense(
    expense_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ExpenseOut:
    """Fetch an expense record owned by the authenticated worker."""
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense record not found")
    ensure_worker_access(expense.worker_id, current_worker)
    return ExpenseOut.model_validate(expense)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> None:
    """Delete an expense record owned by the authenticated worker."""
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense record not found")
    ensure_worker_access(expense.worker_id, current_worker)

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="expense_deleted",
        resource_type="expense",
        resource_id=str(expense.id),
    )
    void_record(db, expense)
    db.commit()
