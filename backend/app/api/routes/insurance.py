"""Phase 19 Insurance Coverage Inventory and Claim Tracking API endpoints."""

from datetime import date
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.insurance import (
    ClaimDraftRequest,
    CoverageInventoryOut,
    InsuranceClaimOut,
    InsurancePolicyCreate,
    InsurancePolicyOut,
)
from app.services.insurance import (
    create_or_replay_claim,
    create_policy,
    escalate_claim_grievance,
    get_coverage_inventory,
    list_claims,
)

router = APIRouter(tags=["insurance"])


@router.get("/coverage", response_model=CoverageInventoryOut)
def read_coverage_inventory(
    as_of_date: date | None = Query(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CoverageInventoryOut:
    """Return worker coverage inventory, duplicate coverage warnings, and benefit discovery."""
    return get_coverage_inventory(db, worker=current_worker, as_of_date=as_of_date)


@router.post("/coverage", response_model=InsurancePolicyOut, status_code=status.HTTP_201_CREATED)
def add_coverage_policy(
    payload: InsurancePolicyCreate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> InsurancePolicyOut:
    """Record a platform, government, or authorized partner insurance policy."""
    return create_policy(db, worker=current_worker, payload=payload)


@router.get("/claims", response_model=list[InsuranceClaimOut])
def list_worker_claims(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[InsuranceClaimOut]:
    """List worker-scoped insurance claim drafts and sandbox submissions."""
    return list_claims(db, worker=current_worker)


@router.post("/claims", response_model=InsuranceClaimOut, status_code=status.HTTP_201_CREATED)
def submit_or_draft_claim(
    payload: ClaimDraftRequest,
    response: Response,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> InsuranceClaimOut:
    """Create or idempotently replay an insurance claim draft or sandbox submission."""
    claim, created = create_or_replay_claim(db, worker=current_worker, payload=payload)
    if not created:
        response.status_code = status.HTTP_200_OK
    return claim


@router.post("/claims/{claim_id}/escalate", response_model=InsuranceClaimOut)
def escalate_worker_claim(
    claim_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> InsuranceClaimOut:
    """Escalate an insurance claim to a worker-owned grievance record."""
    return escalate_claim_grievance(db, worker=current_worker, claim_id=claim_id)
