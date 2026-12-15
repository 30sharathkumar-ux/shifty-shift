"""Authenticated v1 ledger contracts. Only local fixtures can enter the inbox."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.ledger import (
    CanonicalTransaction, DataConnection, FinancialEvidence, LedgerProjection, TransactionCandidate,
)
from app.models.tables import Worker, utcnow
from app.schemas.common import DataProvenance
from app.schemas.financial_extraction import Extraction, Suggestion, SuggestionRequest
from app.services.financial_extraction import suggest
from app.schemas.ledger import (
    CandidateOut, CandidateReview, ConnectionCreate, ConnectionOut, EvidenceImport,
    EconomicType, EvidenceOut, TransactionOut,
)
from app.services import gmail_oauth, inbox, reconciliation, trust_evidence
from app.schemas.trust_evidence import LedgerDetail
from app.schemas import reconciliation as wire
from app.schemas.financial_extraction import CorrectionLabel
from app.integrations.gmail import GmailConnector
from app.integrations.connectors import connector
from app.models.ledger import IngestionJob
from app.schemas.jobs import HealthOut, JobOut, Selection, SyncRequest
from app.models.tables import ConsentRecord
from app.schemas.bank import BANK_PROVIDERS
from app.services.ingestion import enqueue

router = APIRouter(tags=["ledger"])
Database = Annotated[Session, Depends(get_db)]
Current = Annotated[Worker, Depends(get_current_worker)]
Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0, le=100000)]


def fixture_worker(request: Request, worker: Current) -> Worker:
    if not worker.is_synthetic or not request.app.state.settings.demo_enabled:
        raise HTTPException(403, "Synthetic fixtures disabled")
    return worker


FixtureWorker = Annotated[Worker, Depends(fixture_worker)]
RequestKey = Annotated[str, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_.:-]{1,128}$")]


@router.post("/connections/{connection_id}/sync", status_code=202)
def sync(connection_id: UUID, request: Request, worker: Current, db: Database, key: RequestKey,
         payload: SyncRequest = SyncRequest()) -> JobOut:
    with inbox.mutation(db):
        row = inbox.owned(db, worker, DataConnection, connection_id)
        if row.provider == "gmail":
            if not request.app.state.settings.gmail_allowed(worker.id) or payload.scenario != "normal":
                raise HTTPException(403)
        else:
            fixture_worker(request, worker)
            if row.provider == "bank_statement" or (row.provider == "aa_fixture" and payload.scenario != "normal"):
                raise HTTPException(409)
        job = enqueue(db, worker, connection_id, payload, key, provider=row.provider)
    return JobOut.model_validate(job)


@router.get("/connections/{connection_id}/health")
def health(connection_id: UUID, request: Request, worker: Current, db: Database) -> HealthOut:
    row = inbox.owned(db, worker, DataConnection, connection_id)
    status = connection_view(row).status
    more = False
    if status == "active":
        if row.provider == "gmail":
            settings = request.app.state.settings
            ready, more = (GmailConnector(settings, row).health(row.cursor)
                           if settings.gmail_allowed(worker.id) else (False, False))
        elif row.provider in {"bank_statement", "aa_fixture"}:
            fixture_worker(request, worker)
            consent = inbox.owned(db, worker, ConsentRecord, row.consent_id)
            ready = consent.consent_status == "granted" and consent.revoked_at is None
            more = ready and row.provider == "aa_fixture" and row.cursor != "complete"
        else:
            ready, more = connector(row.provider).health(row.cursor)
        status = "ready" if ready else "unavailable"
    return HealthOut(connection_id=row.id, status=status, has_more=more,
                     last_synced_at=row.last_synced_at, revocation_pending=(
                         row.provider == "gmail" and row.status == "revoked" and bool(row.encrypted_credential_ref)
                     ))


@router.post("/inbox/jobs", status_code=202)
def submit(payload: Selection, worker: FixtureWorker, db: Database, key: RequestKey) -> JobOut:
    with inbox.mutation(db):
        job = enqueue(db, worker, payload.connection_id, payload, key)
    return JobOut.model_validate(job)


@router.get("/inbox/jobs", response_model=list[JobOut])
def list_jobs(worker: Current, db: Database, connection_id: UUID | None = None,
              limit: Limit = 50, offset: Offset = 0):
    query = select(IngestionJob).where(IngestionJob.worker_id == worker.id)
    if connection_id:
        query = query.where(IngestionJob.connection_id == connection_id)
    return db.scalars(query.order_by(IngestionJob.created_at.desc(), IngestionJob.id)
                      .limit(limit).offset(offset)).all()


@router.get("/inbox/jobs/{job_id}")
def job_detail(job_id: UUID, worker: Current, db: Database) -> JobOut:
    return JobOut.model_validate(inbox.owned(db, worker, IngestionJob, job_id))


def connection_view(row: DataConnection) -> ConnectionOut:
    view = ConnectionOut.model_validate(row)
    if view.status == "active" and view.expires_at and view.expires_at <= utcnow():
        view.status = "expired"
    return view


@router.get("/connections")
def connections(worker: Current, db: Database, limit: Limit = 50, offset: Offset = 0) -> list[ConnectionOut]:
    rows = db.scalars(select(DataConnection).where(
        DataConnection.worker_id == worker.id,
    ).order_by(DataConnection.created_at.desc(), DataConnection.id).limit(limit).offset(offset))
    return [connection_view(row) for row in rows]


@router.post("/connections")
def create_connection(payload: ConnectionCreate, worker: FixtureWorker, db: Database) -> ConnectionOut:
    with inbox.mutation(db):
        row = inbox.connect(db, worker, payload)
    return connection_view(row)


@router.post("/connections/{connection_id}/revoke")
def revoke_connection(connection_id: UUID, request: Request, worker: Current, db: Database) -> ConnectionOut:
    with inbox.mutation(db):
        row = inbox.owned(db, worker, DataConnection, connection_id)
        if row.status == "active":
            if row.provider in BANK_PROVIDERS:
                consent = inbox.owned(db, worker, ConsentRecord, row.consent_id)
                consent.consent_status = "revoked"
                consent.revoked_at = utcnow()
                db.flush()
            inbox.revoke_connections(db, worker.id, connection_id=connection_id)
            inbox.audit(db, row, "connection_revoked")
    db.refresh(row)
    gmail_oauth.revoke_remote(db, request.app.state.settings, row)
    return connection_view(row)


@router.post("/inbox/imports")
def import_evidence(
    payload: EvidenceImport, worker: FixtureWorker, db: Database,
    key: RequestKey,
) -> CandidateOut:
    with inbox.mutation(db):
        row = inbox.ingest(db, worker, payload, key)
    return CandidateOut.model_validate(row)


@router.get("/inbox/candidates", response_model=list[CandidateOut])
def candidates(
    worker: Current, db: Database,
    connection_id: UUID | None = None,
    review_state: Literal["pending", "confirmed", "rejected"] | None = None,
    limit: Limit = 50, offset: Offset = 0,
):
    query = select(TransactionCandidate).where(TransactionCandidate.worker_id == worker.id)
    if connection_id:
        query = query.join(TransactionCandidate.evidence).where(
            FinancialEvidence.connection_id == connection_id, FinancialEvidence.worker_id == worker.id,
        )
    if review_state:
        query = query.where(TransactionCandidate.review_state == review_state)
    return db.scalars(query.order_by(
        TransactionCandidate.occurred_at.desc(), TransactionCandidate.id,
    ).limit(limit).offset(offset)).all()


@router.post("/inbox/candidates/{candidate_id}/suggest")
def suggest_classification(candidate_id: UUID, payload: SuggestionRequest,
                           worker: FixtureWorker, db: Database) -> Suggestion | None:
    if not payload.allow_external_processing:
        raise HTTPException(403)
    with inbox.mutation(db):
        row = inbox.owned(db, worker, TransactionCandidate, candidate_id)
        connection = inbox.owned(db, worker, DataConnection, row.evidence.connection_id)
        if connection.provider not in BANK_PROVIDERS:
            raise HTTPException(409)
        inbox.require_active(db, worker, connection.id, None, provider=connection.provider)
        db.refresh(row)
        if row.review_state != "pending" or not row.bank or not row.extraction:
            raise HTTPException(409)
        item = Extraction.model_validate(row.extraction)
        return suggest(item, row.bank["description"], consent=payload.allow_external_processing)


@router.post("/inbox/candidates/{candidate_id}/review")
def review_candidate(
    candidate_id: UUID, payload: CandidateReview, request: Request, worker: Current, db: Database,
) -> CandidateOut:
    gmail = request.app.state.settings.gmail_allowed(worker.id)
    if not gmail:
        fixture_worker(request, worker)
    with inbox.mutation(db):
        row = inbox.review(db, worker, candidate_id, payload, gmail=gmail)
    return CandidateOut.model_validate(row)


@router.get("/reconciliation/conflicts")
def review_queue(worker: Current, db: Database, limit: Limit = 25, offset: Offset = 0,
                 candidate_id: UUID | None = None, correction: CorrectionLabel | None = None) -> wire.Workspace:
    if correction and not candidate_id:
        raise HTTPException(422)
    return reconciliation.workspace(db, worker, offset, limit, candidate_id, correction)


@router.post("/reconciliation/resolve")
def resolve(payload: wire.Resolution, request: Request, worker: Current, db: Database, key: RequestKey) -> wire.Change:
    gmail = request.app.state.settings.gmail_allowed(worker.id)
    if not gmail:
        fixture_worker(request, worker)
    with inbox.mutation(db):
        return reconciliation.resolve(db, worker, payload, key, gmail)


@router.get("/transactions")
def transactions(
    worker: Current, db: Database, start_date: date | None = None, end_date: date | None = None,
    category: Annotated[str | None, Query(min_length=1, max_length=64)] = None,
    provenance: DataProvenance | None = None, economic_type: EconomicType | None = None, status: Literal["posted", "voided"] = "posted",
    limit: Limit = 50, offset: Offset = 0,
) -> list[TransactionOut]:
    if start_date and end_date and not 0 <= (end_date - start_date).days <= 365:
        raise HTTPException(422, "Invalid date range")
    event, link = CanonicalTransaction, LedgerProjection
    query = select(event, link).outerjoin(link, and_(
        event.worker_id == link.worker_id, event.id == link.transaction_id,
    )).where(event.worker_id == worker.id, event.status == status)
    if start_date:
        query = query.where(event.effective_date >= start_date)
    if end_date:
        query = query.where(event.effective_date <= end_date)
    if category:
        query = query.where(event.category == category)
    if provenance:
        query = query.where(event.provenance == provenance.value)
    if economic_type:
        query = query.where(event.economic_type == economic_type)
    rows = db.execute(query.order_by(event.occurred_at.desc(), event.id).limit(limit).offset(offset))
    return [trust_evidence.transaction_view(record, worker, projection) for record, projection in rows]


@router.get("/transactions/{transaction_id}/details")
def transaction_detail(transaction_id: UUID, worker: Current, db: Database) -> LedgerDetail:
    tx = inbox.owned(db, worker, CanonicalTransaction, transaction_id)
    return trust_evidence.detail(db, worker, tx)


@router.delete("/inbox/evidence/{evidence_id}", status_code=204)
def remove_evidence(evidence_id: UUID, worker: Current, db: Database) -> None:
    with inbox.mutation(db):
        trust_evidence.remove(db, worker, evidence_id)


@router.get("/transactions/{transaction_id}/evidence", response_model=list[EvidenceOut])
def transaction_evidence(transaction_id: UUID, worker: Current, db: Database):
    inbox.owned(db, worker, CanonicalTransaction, transaction_id)
    evidence, candidate = FinancialEvidence, TransactionCandidate
    return db.scalars(select(evidence).join(candidate, and_(
        candidate.worker_id == evidence.worker_id, candidate.evidence_id == evidence.id,
    )).where(
        evidence.worker_id == worker.id, candidate.transaction_id == transaction_id,
        evidence.retain_until > utcnow(),
        evidence.redacted_at.is_(None),
    )).all()
