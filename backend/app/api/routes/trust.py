"""Trust, Grievance Handling & 4-Pillar Gig Worker BFSI Bundle routes."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import AuditEvent, Worker
from app.schemas.safety import (
    GigWorkerBFSIBundleResponse,
    GrievanceCreateRequest,
    GrievanceTicketOut,
)
from app.services.trust_bundle import (
    build_gig_worker_bfsi_bundle,
    file_grievance_ticket,
    list_grievance_tickets,
    resolve_grievance_ticket,
)

router = APIRouter(prefix="/trust", tags=["trust-grievance-bfsi"])


@router.get("/bfsi-bundle", response_model=GigWorkerBFSIBundleResponse)
def get_bfsi_bundle(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> GigWorkerBFSIBundleResponse:
    """Return the worker's 4-pillar Gig Worker BFSI Bundle (Payments, Credit Readiness, Shock Protection, Savings)."""
    return build_gig_worker_bfsi_bundle(db, worker=current_worker)


@router.get("/grievances", response_model=list[GrievanceTicketOut])
def get_grievances(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[GrievanceTicketOut]:
    """List grievance and payout dispute tickets filed by the worker."""
    return list_grievance_tickets(db, worker_id=current_worker.id)


@router.post(
    "/grievances",
    response_model=GrievanceTicketOut,
    status_code=status.HTTP_201_CREATED,
)
def create_grievance(
    payload: GrievanceCreateRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> GrievanceTicketOut:
    """File a fraud, payout delay, or fee dispute grievance ticket with transparent SLA & audit log."""
    if payload.provider_reference is not None:
        owned = db.scalar(select(AuditEvent.id).where(
            AuditEvent.worker_id == current_worker.id,
            AuditEvent.event_type == "sandbox_payout_requested",
            AuditEvent.resource_id == payload.provider_reference,
        ))
        if owned is None:
            raise HTTPException(404, "Unknown payout reference")
    return file_grievance_ticket(db, worker=current_worker, payload=payload)


@router.post("/grievances/{ticket_id}/resolve", response_model=GrievanceTicketOut)
def resolve_grievance(
    ticket_id: str,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> GrievanceTicketOut:
    """Mark a worker-owned grievance ticket as resolved."""
    ticket = resolve_grievance_ticket(db, worker=current_worker, ticket_id=ticket_id)
    if ticket is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Grievance ticket not found",
        )
    return ticket
