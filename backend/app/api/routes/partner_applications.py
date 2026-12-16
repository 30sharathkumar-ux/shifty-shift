"""Phase 18 Credit Readiness and Sandbox Partner Application routes."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.credit import (
    CreditReadinessOut,
    PartnerApplicationOut,
    PartnerApplicationRequest,
)
from app.services.credit_readiness import (
    assess_credit_readiness,
    list_partner_applications,
    submit_sandbox_partner_application,
    withdraw_partner_application,
)

router = APIRouter(prefix="/partner-applications", tags=["partner-applications"])


@router.get("/readiness", response_model=CreditReadinessOut)
def get_credit_readiness(
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CreditReadinessOut:
    """Return transparent income variability and affordability context (not a lender decision)."""
    return assess_credit_readiness(db, worker=current_worker, currency=currency)


@router.get("", response_model=list[PartnerApplicationOut])
def list_worker_partner_applications(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[PartnerApplicationOut]:
    """List worker-scoped partner application records."""
    return list_partner_applications(db, worker=current_worker)


@router.post("", response_model=PartnerApplicationOut, status_code=status.HTTP_201_CREATED)
def create_sandbox_partner_application(
    payload: PartnerApplicationRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> PartnerApplicationOut:
    """Create a sandbox partner application with separate consent and disclosure."""
    return submit_sandbox_partner_application(db, worker=current_worker, req=payload)


@router.post("/{application_id}/withdraw", response_model=PartnerApplicationOut)
def withdraw_worker_partner_application(
    application_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> PartnerApplicationOut:
    """Withdraw a sandbox partner application and revoke its linked consent."""
    return withdraw_partner_application(db, worker=current_worker, application_id=application_id)
