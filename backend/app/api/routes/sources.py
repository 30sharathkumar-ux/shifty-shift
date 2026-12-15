"""Income source configuration endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import ConsentRecord, IncomeSource, Worker
from app.schemas.source import IncomeSourceCreate, IncomeSourceOut
from app.services.audit import record_audit_event

router = APIRouter(prefix="/sources", tags=["sources"])


@router.get("", response_model=list[IncomeSourceOut])
def list_sources(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[IncomeSourceOut]:
    """List income sources configured by the authenticated worker."""
    rows = db.scalars(
        select(IncomeSource)
        .where(IncomeSource.worker_id == current_worker.id)
        .order_by(IncomeSource.created_at.asc())
    ).all()
    return [IncomeSourceOut.model_validate(r) for r in rows]


@router.post("", response_model=IncomeSourceOut, status_code=status.HTTP_201_CREATED)
def create_source(
    payload: IncomeSourceCreate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> IncomeSourceOut:
    """Add a new gig platform, client, or manual income source."""
    source = IncomeSource(
        worker_id=current_worker.id,
        source_name=payload.source_name.strip(),
        work_category=payload.work_category.value,
        connection_type=payload.connection_type.value,
        connection_status=payload.connection_status,
    )
    db.add(source)
    db.flush()

    db.add(
        ConsentRecord(
            worker_id=current_worker.id,
            data_source=source.source_name,
            purpose="User-configured income source tracking",
            data_categories=["earnings", "deductions", "payout_dates"],
            consent_status="granted",
        )
    )

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="source_created",
        resource_type="income_source",
        resource_id=str(source.id),
        event_metadata={
            "source_name": source.source_name,
            "connection_type": source.connection_type,
        },
    )
    db.commit()
    db.refresh(source)
    return IncomeSourceOut.model_validate(source)


@router.get("/{source_id}", response_model=IncomeSourceOut)
def get_source(
    source_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> IncomeSourceOut:
    """Retrieve a single income source owned by the authenticated worker."""
    source = db.get(IncomeSource, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Income source not found")
    ensure_worker_access(source.worker_id, current_worker)
    return IncomeSourceOut.model_validate(source)
