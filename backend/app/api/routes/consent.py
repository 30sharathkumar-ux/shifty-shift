"""Consent management and audit log endpoints (Section 15 & 18)."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import AuditEvent, ConsentRecord, IncomeSource, Worker
from app.models.ledger import DataConnection
from app.services.gmail_oauth import revoke_remote
from app.schemas.safety import AuditEventOut, ConsentRecordOut
from app.schemas.bank import BANK_PROVIDERS
from app.services.audit import record_audit_event, redact_metadata
from app.services.inbox import revoke_connections

router = APIRouter(tags=["consent-and-audit"])


@router.get("/consent", response_model=list[ConsentRecordOut])
def list_consent_records(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[ConsentRecordOut]:
    """List data-source consent records for the authenticated worker."""
    rows = db.scalars(
        select(ConsentRecord)
        .where(ConsentRecord.worker_id == current_worker.id)
        .order_by(ConsentRecord.granted_at.desc())
    ).all()
    return [ConsentRecordOut.model_validate(r) for r in rows]


@router.post("/consent/{consent_id}/revoke", response_model=ConsentRecordOut)
def revoke_consent(
    consent_id: uuid.UUID,
    request: Request,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ConsentRecordOut:
    """Revoke permission for a connected or imported data source."""
    record = db.get(ConsentRecord, consent_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent record not found")
    ensure_worker_access(record.worker_id, current_worker)

    record.consent_status = "revoked"
    record.revoked_at = datetime.now(timezone.utc)
    db.flush()
    revoke_connections(db, current_worker.id, consent_id=record.id)

    if record.purpose not in BANK_PROVIDERS.values():
        matching_sources = db.scalars(
            select(IncomeSource).where(
                IncomeSource.worker_id == current_worker.id,
                IncomeSource.source_name == record.data_source,
            )
        ).all()
        for src in matching_sources:
            src.connection_status = "paused"

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="consent_revoked",
        resource_type="consent_record",
        resource_id=str(record.id),
        event_metadata={"data_source": record.data_source},
    )
    db.commit()
    for connection in db.scalars(select(DataConnection).where(
        DataConnection.worker_id == current_worker.id, DataConnection.consent_id == record.id,
        DataConnection.provider == "gmail", DataConnection.status == "revoked",
    )).all():
        revoke_remote(db, request.app.state.settings, connection)
    db.refresh(record)
    return ConsentRecordOut.model_validate(record)


@router.post("/consent/{consent_id}/grant", response_model=ConsentRecordOut)
def grant_consent(
    consent_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ConsentRecordOut:
    """Re-grant permission for a previously revoked data source."""
    record = db.get(ConsentRecord, consent_id)
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Consent record not found")
    ensure_worker_access(record.worker_id, current_worker)
    if record.purpose in BANK_PROVIDERS.values():
        raise HTTPException(409)

    record.consent_status = "granted"
    record.revoked_at = None

    matching_sources = db.scalars(
        select(IncomeSource).where(
            IncomeSource.worker_id == current_worker.id,
            IncomeSource.source_name == record.data_source,
        )
    ).all()
    for src in matching_sources:
        src.connection_status = "active"

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="consent_granted",
        resource_type="consent_record",
        resource_id=str(record.id),
        event_metadata={"data_source": record.data_source},
    )
    db.commit()
    db.refresh(record)
    return ConsentRecordOut.model_validate(record)


@router.get("/audit/events", response_model=list[AuditEventOut])
def list_audit_events(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[AuditEventOut]:
    """List recent audit events scoped strictly to the authenticated worker."""
    rows = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.worker_id == current_worker.id)
        .order_by(AuditEvent.created_at.desc())
        .limit(50)
    ).all()
    return [
        AuditEventOut.model_validate(row).model_copy(
            update={"event_metadata": redact_metadata(row.event_metadata)}
        )
        for row in rows
    ]
