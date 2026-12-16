"""Phase 21 Persistent Grievance Cases and Trust Dashboard service."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ledger import (
    CanonicalTransaction,
    FinancialEvidence,
    GrievanceCase,
    InsuranceClaim,
    PlatformSettlement,
)
from app.models.ledger_backfill_v1 import utc
from app.models.tables import AuditEvent, ConsentRecord, Worker, utcnow
from app.schemas.grievance_trust import (
    GrievanceCaseCreate,
    GrievanceCaseOut,
    GrievanceEscalateRequest,
    GrievanceVerifyResolutionRequest,
    TrustDashboardOut,
)
from app.services.audit import record_audit_event


def _to_out(row: GrievanceCase) -> GrievanceCaseOut:
    return GrievanceCaseOut(
        id=row.id,
        worker_id=row.worker_id,
        category=row.category,
        subject=row.subject,
        responsible_institution=row.responsible_institution,
        linked_transaction_id=row.linked_transaction_id,
        linked_settlement_id=row.linked_settlement_id,
        linked_claim_id=row.linked_claim_id,
        evidence_ids=list(row.evidence_ids_json or []),
        status=row.status,
        external_report_confirmed=row.external_report_confirmed,
        authorized_channel=row.authorized_channel,
        resolution_note=row.resolution_note,
        status_history=list(row.status_history_json or []),
        created_at=utc(row.created_at),
    )


def create_grievance_case(
    db: Session,
    *,
    worker: Worker,
    payload: GrievanceCaseCreate,
) -> GrievanceCaseOut:
    if payload.linked_transaction_id is not None:
        tx = db.scalar(
            select(CanonicalTransaction.id).where(
                CanonicalTransaction.id == payload.linked_transaction_id,
                CanonicalTransaction.worker_id == worker.id,
            )
        )
        if tx is None:
            raise HTTPException(status_code=404, detail="Linked transaction not found")

    if payload.linked_settlement_id is not None:
        sett = db.scalar(
            select(PlatformSettlement.id).where(
                PlatformSettlement.id == payload.linked_settlement_id,
                PlatformSettlement.worker_id == worker.id,
            )
        )
        if sett is None:
            raise HTTPException(status_code=404, detail="Linked settlement not found")

    if payload.linked_claim_id is not None:
        clm = db.scalar(
            select(InsuranceClaim.id).where(
                InsuranceClaim.id == payload.linked_claim_id,
                InsuranceClaim.worker_id == worker.id,
            )
        )
        if clm is None:
            raise HTTPException(status_code=404, detail="Linked insurance claim not found")

    if payload.evidence_ids:
        owned_ev = set(
            db.scalars(
                select(FinancialEvidence.id).where(
                    FinancialEvidence.worker_id == worker.id,
                    FinancialEvidence.id.in_(payload.evidence_ids),
                    FinancialEvidence.redacted_at.is_(None),
                )
            ).all()
        )
        if len(owned_ev) != len(set(payload.evidence_ids)):
            raise HTTPException(status_code=404, detail="One or more evidence records not found")

    now = utcnow()
    case_id = uuid.uuid4()
    row = GrievanceCase(
        id=case_id,
        worker_id=worker.id,
        category=payload.category,
        subject=payload.subject.strip(),
        responsible_institution=payload.responsible_institution.strip(),
        linked_transaction_id=payload.linked_transaction_id,
        linked_settlement_id=payload.linked_settlement_id,
        linked_claim_id=payload.linked_claim_id,
        evidence_ids_json=[str(eid) for eid in payload.evidence_ids],
        status="open_under_review",
        external_report_confirmed=False,
        authorized_channel=None,
        resolution_note=None,
        status_history_json=[
            {"status": "open_under_review", "at": now.isoformat(), "note": "Case opened by worker"}
        ],
        created_at=now,
    )
    db.add(row)
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="grievance_case_opened",
        resource_type="grievance_case",
        resource_id=str(case_id),
        event_metadata={
            "category": row.category,
            "institution": row.responsible_institution,
        },
    )
    db.commit()
    db.refresh(row)
    return _to_out(row)


def escalate_case_externally(
    db: Session,
    *,
    worker: Worker,
    case_id: uuid.UUID,
    payload: GrievanceEscalateRequest,
) -> GrievanceCaseOut:
    if not payload.worker_confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Worker confirmation is required before marking external reporting.",
        )
    row = db.scalar(
        select(GrievanceCase).where(
            GrievanceCase.id == case_id,
            GrievanceCase.worker_id == worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance case not found")

    now = utcnow()
    history = list(row.status_history_json or [])
    history.append(
        {
            "status": "external_escalation_confirmed",
            "at": now.isoformat(),
            "channel": payload.authorized_channel.strip(),
        }
    )
    row.status = "external_escalation_confirmed"
    row.external_report_confirmed = True
    row.authorized_channel = payload.authorized_channel.strip()
    row.status_history_json = history
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="grievance_case_escalated",
        resource_type="grievance_case",
        resource_id=str(row.id),
        event_metadata={"authorized_channel": row.authorized_channel},
    )
    db.commit()
    db.refresh(row)
    return _to_out(row)


def verify_case_resolution(
    db: Session,
    *,
    worker: Worker,
    case_id: uuid.UUID,
    payload: GrievanceVerifyResolutionRequest,
) -> GrievanceCaseOut:
    if not payload.verified_by_institution:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cannot mark case resolved or recovered until verified by the responsible institution.",
        )
    row = db.scalar(
        select(GrievanceCase).where(
            GrievanceCase.id == case_id,
            GrievanceCase.worker_id == worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Grievance case not found")

    now = utcnow()
    history = list(row.status_history_json or [])
    history.append(
        {
            "status": "verified_resolved",
            "at": now.isoformat(),
            "note": payload.resolution_note.strip(),
        }
    )
    row.status = "verified_resolved"
    row.resolution_note = payload.resolution_note.strip()
    row.status_history_json = history
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="grievance_case_verified_resolved",
        resource_type="grievance_case",
        resource_id=str(row.id),
    )
    db.commit()
    db.refresh(row)
    return _to_out(row)


def list_cases(db: Session, *, worker_id: uuid.UUID) -> list[GrievanceCaseOut]:
    rows = db.scalars(
        select(GrievanceCase)
        .where(GrievanceCase.worker_id == worker_id)
        .order_by(GrievanceCase.created_at.desc(), GrievanceCase.id)
        .limit(25)
    ).all()
    return [_to_out(r) for r in rows]


def build_trust_dashboard(db: Session, *, worker: Worker) -> TrustDashboardOut:
    consents = db.scalars(select(ConsentRecord).where(ConsentRecord.worker_id == worker.id)).all()
    active_c = sum(1 for c in consents if c.consent_status == "granted")
    revoked_c = sum(1 for c in consents if c.consent_status != "granted")
    events = db.scalars(select(AuditEvent).where(AuditEvent.worker_id == worker.id)).all()
    scam_checks = sum(1 for e in events if e.event_type == "scamshield_analyzed")
    cases = list_cases(db, worker_id=worker.id)
    open_cases = sum(1 for c in cases if c.status != "verified_resolved")
    resolved_cases = sum(1 for c in cases if c.status == "verified_resolved")

    return TrustDashboardOut(
        worker_id=worker.id,
        active_consents_count=active_c,
        revoked_consents_count=revoked_c,
        audit_events_count=len(events),
        scamshield_checks_count=scam_checks,
        open_cases_count=open_cases,
        verified_resolved_cases_count=resolved_cases,
        cases=cases,
        official_escalation_channels=[
            "National Cybercrime Helpline: 1930 / https://cybercrime.gov.in/",
            "Official Paytm / Bank / Platform In-App Help & Support Desk",
            "RBI Ombudsman: https://cms.rbi.org.in/",
        ],
        trust_controls_note=(
            "All consents are revocable, cases require explicit worker confirmation before external reporting, "
            "and automated ScamShield checks never guarantee message safety."
        ),
    )
