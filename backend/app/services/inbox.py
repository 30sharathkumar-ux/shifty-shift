"""Consent-bound, structured fixture intake and explicit candidate transitions."""

from contextlib import contextmanager
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy import case
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ledger import (
    CandidateExtraction, CanonicalTransaction, DataConnection, FinancialEvidence, TransactionCandidate, IngestionJob,
    ReconciliationChange,
)
from app.integrations.connectors import connector
from app.schemas.jobs import QueueEvent
from app.schemas.bank import BANK_PROVIDERS
from app.models.ledger_backfill_v1 import KOLKATA, ZERO, utc
from app.models.tables import ConsentRecord, Earning, Expense, IncomeSource, Worker, utcnow
from app.schemas.ledger import CandidateReview, ConnectionCreate, EvidenceImport
from app.services.audit import record_audit_event
from app.services.financial_extraction import POSTING, normalize, parser_version
from app.services.ledger import claim_operation, content_hash, post_records, replay_record


@contextmanager
def mutation(db: Session):
    """Keep the receipt, state transition, projection and audit in one transaction."""
    try:
        yield
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Conflicting ledger record") from None
    except Exception:
        db.rollback()
        raise


def owned(db: Session, worker: Worker, model, resource_id: UUID):
    row = db.scalar(select(model).where(
        model.worker_id == worker.id, model.id == resource_id,
    ).execution_options(populate_existing=True))
    if row is None:
        raise HTTPException(404, "Record not found")
    return row


def audit(db: Session, row, action: str):
    record_audit_event(
        db, worker_id=row.worker_id, actor_type="worker", event_type=action,
        resource_type=row.__table__.name,
        resource_id=str(row.id), event_metadata={"schema_version": 1},
    )


def connect(db: Session, worker: Worker, payload: ConnectionCreate) -> DataConnection:
    consent = owned(db, worker, ConsentRecord, payload.consent_id)
    if consent.purpose in BANK_PROVIDERS.values():
        raise HTTPException(409)
    # Serialize with consent revocation on both PostgreSQL and SQLite.
    active = db.execute(update(ConsentRecord).where(
        ConsentRecord.id == consent.id, ConsentRecord.worker_id == worker.id,
        ConsentRecord.consent_status == "granted", ConsentRecord.revoked_at.is_(None),
    ).values(consent_status="granted"))
    if active.rowcount != 1:
        raise HTTPException(409, "Consent required")
    existing = db.scalar(select(DataConnection).where(
        DataConnection.worker_id == worker.id, DataConnection.provider == payload.provider,
        DataConnection.consent_id == consent.id,
    ))
    if existing:
        return existing
    row = DataConnection(
        id=uuid4(), worker_id=worker.id, consent_id=consent.id, provider=payload.provider,
        status="active", scope=payload.scope, created_at=utcnow(),
    )
    db.add(row)
    audit(db, row, "connection_created")
    return row


def revoke_connections(db: Session, worker_id: UUID, *, consent_id=None, connection_id=None):
    condition = (DataConnection.consent_id == consent_id if consent_id is not None
                 else DataConnection.id == connection_id)
    revoked = db.execute(update(DataConnection).where(
        DataConnection.worker_id == worker_id, condition, DataConnection.status == "active",
    ).values(status="revoked", cursor=None, encrypted_credential_ref=case(
        (DataConnection.provider == "gmail", DataConnection.encrypted_credential_ref), else_=None,
    ))
        .returning(DataConnection.id, DataConnection.provider)).all()
    for resource_id, provider in revoked:
        db.execute(update(IngestionJob).where(
            IngestionJob.worker_id == worker_id, IngestionJob.connection_id == resource_id,
            IngestionJob.status.in_(("queued", "running", "retry")),
        ).values(status="cancelled", error_category="revoked", payload={}, finished_at=utcnow(),
                 lease_id=None, lease_until=None, cursor=None))
        if provider == "synthetic":
            connector(provider).revoke(resource_id)
    return [resource_id for resource_id, provider in revoked if provider == "gmail"]


def require_active(db: Session, worker: Worker, connection_id: UUID, source_id: UUID | None,
                   *, provider: str = "synthetic"):
    connection = owned(db, worker, DataConnection, connection_id)
    consent = owned(db, worker, ConsentRecord, connection.consent_id)
    if source_id is not None:
        source = owned(db, worker, IncomeSource, source_id)
        if source.source_name != consent.data_source or source.connection_status != "active":
            raise HTTPException(409, "Source outside connection scope")
    # Hold a write lock through intake or posting. An earlier revocation wins.
    active = db.execute(update(DataConnection).where(
        DataConnection.id == connection_id, DataConnection.worker_id == worker.id,
        DataConnection.provider == provider,
        DataConnection.scope == BANK_PROVIDERS.get(
            provider, "gmail_readonly" if provider == "gmail" else "fixture_import"
        ),
        DataConnection.status == "active",
        or_(DataConnection.expires_at.is_(None), DataConnection.expires_at > utcnow()),
    ).values(status="active").execution_options(synchronize_session=False))
    if active.rowcount != 1 or consent.consent_status != "granted" or consent.revoked_at:
        raise HTTPException(409, "Inactive connection or consent")
    return connection


def ingest(db: Session, worker: Worker, payload: EvidenceImport, key: str | None,
           *, provider: str = "synthetic") -> TransactionCandidate:
    require_active(db, worker, payload.connection_id, payload.source_id, provider=provider)
    operation = claim_operation(db, worker.id, key, payload)
    if operation and operation.result:
        return replay_record(db, operation, TransactionCandidate)
    evidence = db.scalar(select(FinancialEvidence).where(
        FinancialEvidence.worker_id == worker.id,
        FinancialEvidence.connection_id == payload.connection_id,
        FinancialEvidence.external_id == payload.external_id,
    ))
    digest = content_hash(payload)
    bank = payload.bank if isinstance(payload, QueueEvent) else None
    if provider in BANK_PROVIDERS and bank is None:
        raise HTTPException(422)
    if bank:
        # Same-source identity survives overlapping periods and renewed grants.
        # Narration and balance annotations can vary between exports. Date,
        # direction, amount and economic classification are material.
        prior = db.scalars(select(TransactionCandidate).join(TransactionCandidate.evidence).join(
            DataConnection, (DataConnection.id == FinancialEvidence.connection_id)
            & (DataConnection.worker_id == FinancialEvidence.worker_id),
        ).where(
            TransactionCandidate.worker_id == worker.id, DataConnection.provider == provider,
            FinancialEvidence.external_id == payload.external_id,
        )).all()
        for candidate in prior:
            original = candidate.analysis.snapshot if candidate.analysis else {
                "economic_type": candidate.economic_type, "expense_type": candidate.expense_type,
            }
            if (utc(candidate.occurred_at) != utc(payload.occurred_at)
                    or candidate.amount != Decimal(payload.amount)
                    or candidate.direction != payload.direction
                    or original["economic_type"] != payload.economic_type
                    or original["expense_type"] != payload.expense_type):
                raise HTTPException(409)
        for candidate in prior:
            if candidate.evidence.connection_id == payload.connection_id or candidate.review_state != "pending":
                return candidate
    if evidence:
        if evidence.content_hash != digest and isinstance(payload, QueueEvent) and payload.parser == "document":
            # Existing documents carried a different preview score. Replay only if every
            # financial field still matches the original hash with its original score.
            old = db.scalar(select(TransactionCandidate).where(TransactionCandidate.evidence_id == evidence.id))
            if old:
                scores = [old.confidence]
                if old.confidence is not None:
                    scores += [old.confidence.normalize(), old.confidence.quantize(Decimal("0.01"))]
                for score in scores:
                    if content_hash(payload.model_copy(update={"confidence": score})) == evidence.content_hash:
                        digest = evidence.content_hash
                        break
        if evidence.content_hash != digest:
            raise HTTPException(409, "External ID already used for different content")
        candidate = db.scalar(select(TransactionCandidate).where(
            TransactionCandidate.worker_id == worker.id,
            TransactionCandidate.evidence_id == evidence.id,
        ))
        if candidate is None:
            raise HTTPException(409, "Missing review record")
    else:
        now = utcnow()
        fields = {"economic_type": payload.economic_type, "direction": payload.direction}
        parser = "structured"
        if isinstance(payload, QueueEvent):
            parser = payload.parser
            if payload.economic_type == "earning" and payload.reference and payload.parser in {"csv", "document", "message"}:
                fields["operation_reference"] = payload.reference
            if payload.breakdown:
                fields.update(payload.breakdown.model_dump(mode="json", exclude_none=True))
            if bank:
                fields.update({f"bank_{key}": value for key, value in bank.model_dump(
                    mode="json", exclude_none=True,
                ).items()})
        evidence = FinancialEvidence(
            id=uuid4(), worker_id=worker.id, connection_id=payload.connection_id,
            external_id=payload.external_id, observed_at=now, content_hash=digest,
            provenance="imported", parser_version=parser_version(parser), retain_until=now + timedelta(days=30),
            sanitized_fields=fields,
        )
        db.add(evidence)
        db.flush()
        candidate = TransactionCandidate(
            **payload.model_dump(exclude={"schema_version", "connection_id", "external_id",
                                          "amount", "breakdown", "parser", "bank", "facts", "csv_bonus"}),
            id=uuid4(), worker_id=worker.id, evidence_id=evidence.id,
            amount=Decimal(payload.amount), review_state="pending", version=1,
            validation_errors=["unclassified"] if payload.economic_type == "unknown" else [],
        )
        if isinstance(payload, QueueEvent):
            source = owned(db, worker, IncomeSource, payload.source_id) if payload.source_id else None
            extracted = normalize(payload, source.source_name if source else None)
            if extracted.confidence_band == "abstain":
                candidate.validation_errors = extracted.reasons
            if extracted.reference is None:
                candidate.reference = None
            candidate.analysis = CandidateExtraction(
                worker_id=worker.id, snapshot=extracted.model_dump(mode="json"),
            )
        db.add(candidate)
        audit(db, candidate, "candidate_created")
    if operation:
        operation.result = {"id": str(candidate.id)}
    return candidate


def post_candidate(db: Session, worker: Worker, row: TransactionCandidate, *, replacement=False, separate=False) -> UUID:
    shared = dict(worker_id=worker.id, currency=row.currency, data_provenance="imported")
    if row.economic_type == "earning":
        parts = row.breakdown or {}
        reference = row.reference or row.evidence.sanitized_fields.get("operation_reference")
        if separate and reference and db.scalar(select(Earning.id).where(
            Earning.worker_id == worker.id, Earning.source_id == row.source_id, Earning.reference_id == reference,
        )):
            # Preserve the colliding reference on the evidence, never invent an external ID.
            reference = None
        earning = Earning(
            **shared, source_id=row.source_id, earned_at=row.occurred_at,
            gross_amount=Decimal(parts.get("gross_amount", row.amount)),
            incentive_amount=Decimal(parts.get("incentive_amount", ZERO)),
            tip_amount=Decimal(parts.get("tip_amount", ZERO)),
            deduction_amount=Decimal(parts.get("deduction_amount", ZERO)),
            payout_at=datetime.fromisoformat(parts["payout_at"]) if parts.get("payout_at") else None,
            # Legacy earning projections use a private operation key for duplicate protection.
            reference_id=reference,
            verification_status="imported",
        )
        return post_records(db, worker, [earning], recorded_via="inbox")[0]
    if row.economic_type == "expense":
        expense = Expense(
            **shared, amount=row.amount, category=row.category, expense_type=row.expense_type,
            spent_at=row.occurred_at, source="imported",
        )
        return post_records(db, worker, [expense], recorded_via="inbox")[0]

    # A receipt, transfer, refund or loan is never a second earning or expense.
    occurred = utc(row.occurred_at)
    event = CanonicalTransaction(
        id=uuid4(), worker_id=worker.id, operation_key=f"candidate:{row.id}" + (f":{uuid4()}" if replacement else ""),
        economic_type=row.economic_type, direction=row.direction, amount=row.amount,
        currency=row.currency, category=row.category, occurred_at=occurred,
        effective_date=occurred.astimezone(KOLKATA).date(),
        received_at=occurred if row.economic_type == "payout_receipt" else None,
        mode="synthetic", provenance="imported", verification_status="imported",
        review_state="confirmed", status="posted", created_at=utcnow(), recorded_via="inbox",
        incentive_amount=ZERO, tip_amount=ZERO, deduction_amount=ZERO,
    )
    db.add(event)
    db.flush()
    return event.id


def review(db: Session, worker: Worker, candidate_id: UUID, payload: CandidateReview, *, gmail=False,
           resolution=None):
    from app.services import reconciliation

    reconciliation.serialize(db, worker.id)
    target = "confirmed" if payload.decision == "confirm" else "rejected"
    # Claim the pending version before creating a financial record. Re-read
    # after the lock so concurrent, identical reviews replay the same result.
    claimed = db.execute(update(TransactionCandidate).where(
        TransactionCandidate.id == candidate_id, TransactionCandidate.worker_id == worker.id,
        TransactionCandidate.review_state == "pending", TransactionCandidate.version == payload.version,
    ).values(version=payload.version))
    row = owned(db, worker, TransactionCandidate, candidate_id)
    if claimed.rowcount != 1:
        if row.review_state == target and row.version == payload.version + 1:
            prior = row.analysis
            if (payload.correction == (prior.corrected_label if prior else None)
                    and payload.allow_evaluation == (prior.allow_evaluation if prior else False)):
                return row
        raise HTTPException(409, "Stale or conflicting review")
    if target == "confirmed":
        evidence = owned(db, worker, FinancialEvidence, row.evidence_id)
        connection = owned(db, worker, DataConnection, evidence.connection_id)
        if (connection.provider == "gmail") != gmail:
            raise HTTPException(403)
        require_active(db, worker, evidence.connection_id, row.source_id, provider=connection.provider)
        if payload.correction:
            snapshot = row.extraction
            if not snapshot or payload.correction not in snapshot["corrections"]:
                raise HTTPException(409, "Correction unavailable")
            kind, direction, expense_type, category = POSTING[payload.correction]
            if direction and direction != row.direction:
                raise HTTPException(409)
            row.economic_type, row.expense_type, row.category = kind, expense_type, category
            row.validation_errors = []
            row.analysis.corrected_label = payload.correction
            row.analysis.corrected_at = utcnow()
            row.analysis.allow_evaluation = payload.allow_evaluation
            audit(db, row, "classification_corrected")
        if row.validation_errors or row.economic_type == "unknown" or not evidence.available:
            raise HTTPException(409, "Unclassified or expired evidence")
        row.transaction_id = reconciliation.confirm(db, worker, row, gmail, resolution)
    row.review_state = target
    row.version += 1
    audit(db, row, f"candidate_{target}")
    return row


def evaluation_labels(db: Session, worker: Worker):
    """Local, consent-bound label pairs only. Exclude expired or disconnected sources."""
    now = utcnow()
    query = (
        select(CandidateExtraction).join(TransactionCandidate).join(TransactionCandidate.evidence)
        .join(DataConnection, DataConnection.id == FinancialEvidence.connection_id)
        .join(ConsentRecord, ConsentRecord.id == DataConnection.consent_id)
        .where(
            CandidateExtraction.worker_id == worker.id,
            CandidateExtraction.allow_evaluation.is_(True),
            ~select(ReconciliationChange.revision).where(
                ReconciliationChange.worker_id == worker.id,
                ReconciliationChange.candidate_id == TransactionCandidate.id,
                ReconciliationChange.action == "correct",
            ).exists(),
            TransactionCandidate.review_state == "confirmed",
            FinancialEvidence.retain_until > now,
            FinancialEvidence.redacted_at.is_(None),
            DataConnection.status == "active",
            or_(DataConnection.expires_at.is_(None), DataConnection.expires_at > now),
            ConsentRecord.consent_status == "granted", ConsentRecord.revoked_at.is_(None),
        )
    )
    for record in db.scalars(query):
        yield record.snapshot["parser_version"], record.snapshot["classification"], record.corrected_label
