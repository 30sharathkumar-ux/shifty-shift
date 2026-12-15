"""Multi-source earning ledger and CSV import endpoints."""

from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, IncomeSource, Worker
from app.schemas.csv_import import (
    CsvImportCommitRequest,
    CsvImportCommitResponse,
    CsvImportPreviewRequest,
    CsvImportPreviewResponse,
)
from app.schemas.earning import EarningCreate, EarningOut
from app.schemas.jobs import JobOut, SelectedCsv
from app.services.ingestion import enqueue
from app.services.inbox import mutation
from app.services.audit import record_audit_event
from app.services.ledger import IdempotencyKey, claim_operation, post_records, replay_record, void_record
from app.services.csv_import import CsvImportError, commit_csv_import, preview_csv_import

MAX_CSV_UPLOAD_BYTES = 1_048_576  # 1 MB limit per Section 15 file validation rules

router = APIRouter(prefix="/earnings", tags=["earnings"])


@router.get("", response_model=list[EarningOut])
def list_earnings(
    source_id: uuid.UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[EarningOut]:
    """List earning records for the authenticated worker with optional filters."""
    stmt = select(Earning).where(Earning.worker_id == current_worker.id)
    if source_id is not None:
        _get_owned_source(db, source_id, current_worker)
        stmt = stmt.where(Earning.source_id == source_id)
    if start_date is not None:
        stmt = stmt.where(Earning.earned_at >= start_date)
    if end_date is not None:
        stmt = stmt.where(Earning.earned_at <= end_date)
    stmt = stmt.order_by(Earning.earned_at.desc())

    rows = db.scalars(stmt).all()
    return [EarningOut.model_validate(r) for r in rows]


@router.post("", response_model=EarningOut, status_code=status.HTTP_201_CREATED)
def create_earning(
    payload: EarningCreate,
    idempotency_key: IdempotencyKey = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> EarningOut:
    """Record a new earning entry linked to an owned income source."""
    _get_owned_source(db, payload.source_id, current_worker)
    operation = claim_operation(db, current_worker.id, idempotency_key, payload)
    if operation and operation.result:
        return EarningOut.model_validate(replay_record(db, operation, Earning))

    if payload.reference_id:
        duplicate = db.scalar(
            select(Earning).where(
                Earning.worker_id == current_worker.id,
                Earning.source_id == payload.source_id,
                Earning.reference_id == payload.reference_id,
            )
        )
        if duplicate is not None:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate earning reference_id for this income source",
            )

    earning = Earning(
        worker_id=current_worker.id,
        source_id=payload.source_id,
        gross_amount=payload.gross_amount,
        incentive_amount=payload.incentive_amount,
        tip_amount=payload.tip_amount,
        deduction_amount=payload.deduction_amount,
        currency=payload.currency,
        earned_at=payload.earned_at,
        payout_at=payload.payout_at,
        reference_id=payload.reference_id,
        verification_status=payload.verification_status.value,
        data_provenance=payload.data_provenance.value,
        notes=payload.notes,
    )
    try:
        post_records(db, current_worker, [earning])
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate earning record detected",
        ) from exc

    if operation:
        operation.result = {"id": str(earning.id)}
    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="earning_recorded",
        resource_type="earning",
        resource_id=str(earning.id),
        event_metadata={
            "source_id": str(earning.source_id),
            "data_provenance": earning.data_provenance,
            "verification_status": earning.verification_status,
        },
    )
    db.commit()
    db.refresh(earning)
    return EarningOut.model_validate(earning)


def _get_owned_source(db: Session, source_id: uuid.UUID, current_worker: Worker) -> IncomeSource:
    source = db.get(IncomeSource, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Income source not found")
    ensure_worker_access(source.worker_id, current_worker)
    return source


@router.post("/import/preview", response_model=CsvImportPreviewResponse)
def preview_csv_earnings_import(
    payload: CsvImportPreviewRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CsvImportPreviewResponse:
    """Parse and preview CSV earnings records with duplicate and validation checks."""
    source = _get_owned_source(db, payload.source_id, current_worker)
    try:
        return preview_csv_import(
            db,
            worker_id=current_worker.id,
            source=source,
            csv_content=payload.csv_content,
            default_currency=payload.default_currency,
        )
    except CsvImportError as exc:
        raise HTTPException(status_code=422, detail="Invalid CSV") from exc


@router.post("/import/upload-preview", response_model=CsvImportPreviewResponse)
async def upload_csv_earnings_preview(
    source_id: uuid.UUID = Form(...),
    default_currency: str = Form(default="INR"),
    file: UploadFile = File(...),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CsvImportPreviewResponse:
    """Validate an uploaded .csv file (type + size) and return a deduplicated preview."""
    source = _get_owned_source(db, source_id, current_worker)

    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are accepted",
        )

    raw_bytes = await file.read(MAX_CSV_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_CSV_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV file exceeds maximum 1 MB size limit",
        )

    try:
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded text",
        ) from exc

    try:
        return preview_csv_import(
            db,
            worker_id=current_worker.id,
            source=source,
            csv_content=csv_text,
            default_currency=default_currency,
        )
    except CsvImportError as exc:
        raise HTTPException(status_code=422, detail="Invalid CSV") from exc


@router.post("/import/commit", response_model=CsvImportCommitResponse, status_code=status.HTTP_201_CREATED,
             responses={202: {"model": JobOut, "description": "Queued for inbox review"}})
def commit_csv_earnings_import(
    payload: CsvImportCommitRequest,
    request: Request,
    idempotency_key: IdempotencyKey = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CsvImportCommitResponse | Response:
    """Confirm and persist validated non-duplicate CSV earning records."""
    source = _get_owned_source(db, payload.source_id, current_worker)
    if payload.connection_id is not None:
        if not current_worker.is_synthetic or not request.app.state.settings.demo_enabled:
            raise HTTPException(403)
        if not idempotency_key or payload.default_currency != "INR" or not payload.confirmed:
            raise HTTPException(422)
        selection = SelectedCsv(kind="csv", connection_id=payload.connection_id,
                                source_id=source.id, csv_content=payload.csv_content)
        with mutation(db):
            job = enqueue(db, current_worker, payload.connection_id, selection, idempotency_key)
        return Response(JobOut.model_validate(job).model_dump_json(), status_code=202,
                        media_type="application/json")
    try:
        operation = claim_operation(db, current_worker.id, idempotency_key, payload)
        if operation and operation.result:
            return CsvImportCommitResponse.model_validate(operation.result)
        return commit_csv_import(
            db,
            operation=operation,
            worker_id=current_worker.id,
            source=source,
            csv_content=payload.csv_content,
            default_currency=payload.default_currency,
            confirmed=payload.confirmed,
        )
    except CsvImportError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail="Invalid CSV") from exc


@router.get("/{earning_id}", response_model=EarningOut)
def get_earning(
    earning_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> EarningOut:
    """Fetch a single earning record owned by the authenticated worker."""
    earning = db.get(Earning, earning_id)
    if earning is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Earning record not found")
    ensure_worker_access(earning.worker_id, current_worker)
    return EarningOut.model_validate(earning)


@router.delete("/{earning_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_earning(
    earning_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> None:
    """Delete an earning record owned by the authenticated worker."""
    earning = db.get(Earning, earning_id)
    if earning is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Earning record not found")
    ensure_worker_access(earning.worker_id, current_worker)

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="earning_deleted",
        resource_type="earning",
        resource_id=str(earning.id),
    )
    void_record(db, earning)
    db.commit()
