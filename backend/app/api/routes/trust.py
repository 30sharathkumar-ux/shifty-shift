"""Trust, Grievance Handling & 4-Pillar Gig Worker BFSI Bundle routes."""

from fastapi import APIRouter, Depends, HTTPException, status
import uuid
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import AuditEvent, Worker
from app.schemas.grievance_trust import (
    GrievanceCaseCreate,
    GrievanceCaseOut,
    GrievanceEscalateRequest,
    GrievanceVerifyResolutionRequest,
    TrustDashboardOut,
)
from app.schemas.safety import (
    GigWorkerBFSIBundleResponse,
    GrievanceCreateRequest,
    GrievanceTicketOut,
)
from app.services.grievance_cases import (
    build_trust_dashboard,
    create_grievance_case,
    escalate_case_externally,
    list_cases,
    verify_case_resolution,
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


@router.get("/dashboard", response_model=TrustDashboardOut)
def get_trust_dashboard(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> TrustDashboardOut:
    """Return Trust Dashboard summarizing consents, ScamShield checks, and persistent cases."""
    return build_trust_dashboard(db, worker=current_worker)


@router.get("/cases", response_model=list[GrievanceCaseOut])
def get_persistent_cases(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[GrievanceCaseOut]:
    """List persistent grievance cases for the signed-in worker."""
    return list_cases(db, worker_id=current_worker.id)


@router.post("/cases", response_model=GrievanceCaseOut, status_code=status.HTTP_201_CREATED)
def open_persistent_case(
    payload: GrievanceCaseCreate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> GrievanceCaseOut:
    """Open a persistent grievance case linked to owned transactions, settlements, claims, or evidence."""
    return create_grievance_case(db, worker=current_worker, payload=payload)


@router.post("/cases/{case_id}/escalate", response_model=GrievanceCaseOut)
def escalate_persistent_case(
    case_id: uuid.UUID,
    payload: GrievanceEscalateRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> GrievanceCaseOut:
    """Confirm worker-approved external escalation through an official channel."""
    return escalate_case_externally(
        db, worker=current_worker, case_id=case_id, payload=payload
    )


@router.post("/cases/{case_id}/verify-resolution", response_model=GrievanceCaseOut)
def verify_persistent_case_resolution(
    case_id: uuid.UUID,
    payload: GrievanceVerifyResolutionRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> GrievanceCaseOut:
    """Record verified institutional resolution without premature recovery claims."""
    return verify_case_resolution(
        db, worker=current_worker, case_id=case_id, payload=payload
    )
