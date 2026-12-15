"""Read redacted accounting evidence and remove optional source details."""

from uuid import UUID

from sqlalchemy import and_, or_, select

from app.models.ledger import (
    CanonicalTransaction as Tx, DataConnection, FinancialEvidence as Evidence, LedgerProjection,
    ReconciliationChange as Change, TransactionCandidate as Candidate,
)
from app.models.ledger_backfill_v1 import utc
from app.models.tables import AuditEvent, ConsentRecord, utcnow
from app.schemas.ledger import ProjectionOut, TransactionOut
from app.schemas.trust_evidence import EvidenceAmounts, EvidenceAudit, EvidenceTrace, LedgerCorrection, LedgerDetail
from app.services import inbox, reconciliation
from app.services.audit import record_audit_event


def transaction_view(tx, worker, projection=None):
    view = TransactionOut.model_validate(tx)
    # This deployment has no authenticated live ledger source. Stored claims are
    # retained for history, independently of effective mode and source trust.
    view.mode = "synthetic" if worker.is_synthetic or tx.mode == "synthetic" else "sandbox"
    if projection:
        view.projection = ProjectionOut.model_validate(projection)
    return view


def source_trust(evidence, provider):
    parser = evidence.parser_version
    if provider == "aa_fixture" or parser.startswith("fixture") or (
        provider == "synthetic" and parser.startswith("structured")
    ):
        return "simulated"
    if provider == "bank_statement" or parser.startswith("document"):
        return "uploaded_document"
    if parser.startswith("csv"):
        return "imported_file"
    return "unverified_alert"


def observation(tx, row, connection, consent):
    evidence = row.evidence
    if evidence.redacted_at:
        freshness = "deleted"
    elif not evidence.available:
        freshness = "expired"
    else:
        freshness = "retained"
    status = connection.status
    if consent.consent_status != "granted" or consent.revoked_at:
        status = "revoked"
    elif status == "active" and connection.expires_at and utc(connection.expires_at) <= utcnow():
        status = "expired"
    snapshot = row.extraction or {}
    parts = row.breakdown or {}
    settlement = parts.get("settlement") or {}
    # Include only typed financial fields supplied by the parser. Even a
    # sanitized memo, account mask or reference is outside this view.
    return EvidenceTrace(
        evidence_id=evidence.id, source=evidence.parser_version,
        source_trust=source_trust(evidence, connection.provider),
        observed_at=evidence.observed_at, retain_until=evidence.retain_until, removed_at=evidence.redacted_at,
        freshness=freshness, connection_status=status, provenance=evidence.provenance,
        confidence_band=snapshot.get("confidence_band"), parser_confidence=row.confidence if evidence.available else None,
        amounts=EvidenceAmounts(amount=row.amount, currency=row.currency,
            gross_amount=parts.get("gross_amount"), incentive_amount=parts.get("incentive_amount"),
            tip_amount=parts.get("tip_amount"), deduction_amount=parts.get("deduction_amount"),
            expected_payout=settlement.get("expected_payout")) if evidence.available else None,
        amount_basis=("sum_of_components" if parts else "source_field") if evidence.available else None,
        current=row.transaction_id == tx.id,
    )


def recorded_basis(tx):
    source = tx.recorded_via or "historical_ledger"
    trust = {"demo_seed": "simulated", "csv_import": "imported_file",
             "worker_entry": "worker_reported"}.get(source, "historical_record")
    earnings = tx.economic_type == "earning"
    return EvidenceTrace(
        evidence_id=None, source=source, source_trust=trust, observed_at=tx.created_at,
        retain_until=None, removed_at=None, freshness="ledger_record", connection_status=None,
        provenance=tx.provenance, confidence_band=None, parser_confidence=None,
        amounts=EvidenceAmounts(amount=tx.amount, currency=tx.currency,
            gross_amount=tx.amount - tx.incentive_amount - tx.tip_amount if earnings else None,
            incentive_amount=tx.incentive_amount if earnings else None, tip_amount=tx.tip_amount if earnings else None,
            deduction_amount=tx.deduction_amount if earnings else None),
        amount_basis="ledger_fields", current=True,
    )


def detail(db, worker, tx):
    # Read revision before loading members so any subsequent change makes a
    # staged correction stale. Phase 09 remains the sole correction writer.
    revision = reconciliation.revision(db, worker.id)
    changes = db.scalars(select(Change).where(Change.worker_id == worker.id,
        or_(Change.transaction_id == tx.id, Change.previous_id == tx.id)).order_by(Change.revision)).all()
    historical = {change.candidate_id for change in changes if change.candidate_id}
    rows = db.execute(select(Candidate, DataConnection, ConsentRecord).join(Candidate.evidence).join(
        DataConnection, and_(DataConnection.worker_id == Evidence.worker_id,
                             DataConnection.id == Evidence.connection_id),
    ).join(ConsentRecord, and_(ConsentRecord.worker_id == DataConnection.worker_id,
                               ConsentRecord.id == DataConnection.consent_id)).where(
        Candidate.worker_id == worker.id, or_(Candidate.transaction_id == tx.id, Candidate.id.in_(historical)),
    ).order_by(Evidence.observed_at, Evidence.id)).all()
    evidence = [observation(tx, row, connection, consent) for row, connection, consent in rows]
    if not evidence or reconciliation.independent_post(db, tx) or tx.recorded_via in (
        "csv_import", "worker_entry", "demo_seed",
    ):
        evidence.insert(0, recorded_basis(tx))
    ids = {str(row.evidence.id): row.evidence.id for row, _, _ in rows}
    candidate_ids = {str(row.id): row for row, _, _ in rows}
    auto = db.scalars(select(AuditEvent).where(
        AuditEvent.worker_id == worker.id,
        or_(
            and_(AuditEvent.resource_type == "financial_evidence", AuditEvent.resource_id.in_(ids),
                 AuditEvent.event_type.in_(("evidence_removed", "evidence_expired"))),
            and_(AuditEvent.resource_type.in_(("transaction", "canonical_transactions")),
                 AuditEvent.resource_id == str(tx.id), AuditEvent.event_type == "transaction_voided"),
            and_(AuditEvent.resource_type == "transaction_candidates", AuditEvent.resource_id.in_(candidate_ids),
                 AuditEvent.event_type == "classification_corrected"),
        ),
    )).all()
    by_candidate = {row.id: row for row, _, _ in rows}
    audit = [EvidenceAudit(action=change.action, actor="worker", at=change.created_at,
        transaction_id=change.transaction_id, previous_id=change.previous_id,
        evidence_id=by_candidate[change.candidate_id].evidence_id if change.candidate_id in by_candidate else None,
        classification=change.explanation[1] if change.action == "correct" else None,
    ) for change in changes if change.action != "allocate"]
    for event in auto:
        row = candidate_ids.get(event.resource_id) if event.resource_type == "transaction_candidates" else None
        audit.append(EvidenceAudit(action=event.event_type, at=event.created_at,
            actor="system" if event.actor_type == "system" else "worker",
            evidence_id=row.evidence_id if row else ids.get(event.resource_id),
            classification=row.analysis.corrected_label if row and row.analysis else None))
    correction = None
    current = [row for row, _, _ in rows if row.transaction_id == tx.id]
    active_evidence = any(item.current and item.freshness == "retained"
                          and item.connection_status == "active" for item in evidence)
    if (tx.status == "posted" and len(current) == 1 and active_evidence
            and not reconciliation.independent_post(db, tx)
            and not any(tx.id in pair for pair in reconciliation.allocations(db, worker.id))):
        row = current[0]
        choices = reconciliation.correction_choices(db, tx, row)
        if choices:
            correction = LedgerCorrection(candidate_id=row.id, classifications=choices, revision=revision)
    return LedgerDetail(transaction=transaction_view(tx, worker, db.get(LedgerProjection, tx.id)),
                        original_mode=tx.mode, evidence=evidence,
                        audit=sorted(audit, key=lambda item: item.at), correction=correction)


def redact(db, evidence, *, expired=False):
    """Retain only accounting facts and deduplication controls."""
    if evidence.redacted_at:
        return
    evidence.redacted_at = utcnow()
    evidence.sanitized_fields = {}
    row = db.scalar(select(Candidate).where(Candidate.worker_id == evidence.worker_id,
                                            Candidate.evidence_id == evidence.id))
    if row:
        row.reference = row.masked_account = row.platform = row.confidence = None
        if row.review_state == "pending":
            row.review_state, row.version = "rejected", 2
        if row.analysis:
            # Protect bank overlap checks and idempotent confirmation replay.
            row.analysis.snapshot = {key: value for key, value in row.analysis.snapshot.items()
                                     if key in ("parser_version", "economic_type", "expense_type")}
    record_audit_event(db, worker_id=evidence.worker_id, resource_type="financial_evidence",
        resource_id=str(evidence.id), actor_type="system" if expired else "worker",
        event_type="evidence_expired" if expired else "evidence_removed")


def remove(db, worker, evidence_id: UUID):
    reconciliation.serialize(db, worker.id)
    redact(db, inbox.owned(db, worker, Evidence, evidence_id))


def prune_expired(db, limit=100):
    """Erase expired payloads in bounded batches. Reads hide them immediately."""
    cutoff = utcnow()
    rows = db.execute(select(Evidence.worker_id, Evidence.id).where(
        Evidence.retain_until <= cutoff, Evidence.redacted_at.is_(None),
    ).order_by(Evidence.retain_until, Evidence.id).limit(limit)).all()
    with inbox.mutation(db):
        for worker_id, evidence_id in sorted(rows):
            reconciliation.serialize(db, worker_id)
            evidence = db.get(Evidence, evidence_id, populate_existing=True)
            if evidence and utc(evidence.retain_until) <= cutoff:
                redact(db, evidence, expired=True)
    return len(rows)
