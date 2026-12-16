"""Phase 17 Worker-Controlled Income Passport API endpoints."""

from datetime import date, timedelta
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.ledger_backfill_v1 import KOLKATA
from app.models.tables import Worker, utcnow
from app.schemas.passport import (
    PassportExportOut,
    PassportExportRequest,
    PassportPreviewOut,
    PassportRecordSummary,
    SharedPassportOut,
)
from app.services.passport import (
    build_passport_preview,
    export_passport,
    list_passports,
    read_shared_passport,
    revoke_passport,
)

router = APIRouter(prefix="/passport", tags=["passport"])


@router.get("", response_model=PassportPreviewOut)
def preview_income_passport(
    period_start: date | None = Query(default=None),
    period_end: date | None = Query(default=None),
    currency: str = Query(default="INR", min_length=3, max_length=3),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> PassportPreviewOut:
    """Preview a period-based redacted Income Passport reconciled to posted totals."""
    end = period_end or utcnow().astimezone(KOLKATA).date()
    start = period_start or (end - timedelta(days=29))
    return build_passport_preview(
        db,
        worker=current_worker,
        start_date=start,
        end_date=end,
        currency=currency,
    )


@router.post("", response_model=PassportExportOut, status_code=status.HTTP_201_CREATED)
def create_income_passport_export(
    payload: PassportExportRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> PassportExportOut:
    """Create a worker-reviewed, expiring, revocable Income Passport share & export."""
    return export_passport(db, worker=current_worker, req=payload)


@router.get("/exports", response_model=list[PassportRecordSummary])
def list_income_passports(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[PassportRecordSummary]:
    """List exported Income Passports owned by the signed-in worker."""
    return list_passports(db, worker=current_worker)


@router.post("/{passport_id}/revoke", response_model=PassportRecordSummary)
def revoke_income_passport(
    passport_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> PassportRecordSummary:
    """Revoke a previously shared Income Passport immediately."""
    return revoke_passport(db, worker=current_worker, passport_id=passport_id)


@router.get("/share/{share_token}", response_model=SharedPassportOut)
def view_shared_income_passport(
    share_token: str,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> SharedPassportOut:
    """Read an active, unrevoked shared Income Passport via its opaque share token."""
    _ = current_worker
    return read_shared_passport(db, share_token=share_token)
