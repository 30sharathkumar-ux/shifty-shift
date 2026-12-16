"""Phase 19 Insurance Coverage Inventory and Idempotent Claim Draft Service.

Tracks platform, government, and authorized partner coverage without automatic
enrollment, guaranteed claim outcomes, or unsafe work suggestions.
"""

from collections import defaultdict
from datetime import date, timedelta
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ledger import FinancialEvidence, InsuranceClaim, InsurancePolicy
from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.models.tables import Worker, utcnow
from app.schemas.insurance import (
    BenefitDiscoveryItem,
    ClaimDraftRequest,
    CoverageInventoryOut,
    InsuranceClaimOut,
    InsurancePolicyCreate,
    InsurancePolicyOut,
)
from app.services.audit import record_audit_event
from app.services.financial_engine import quantize_money

SAFETY_NOTICE = (
    "Coverage visibility never guarantees claim approval and must never be treated as a reason "
    "to ride in unsafe weather, speed, or work excessive hours."
)

CLAIM_DISCLAIMER = (
    "Simulated partner workflow only — live insurer claim submission requires an authorized "
    "partner integration and explicit worker consent."
)


def _expiry_status(effective_to: date, ref_date: date) -> str:
    if effective_to < ref_date:
        return "expired"
    if effective_to <= ref_date + timedelta(days=30):
        return "expiring_soon"
    return "active"


def _policy_to_out(row: InsurancePolicy, ref_date: date) -> InsurancePolicyOut:
    return InsurancePolicyOut(
        id=row.id,
        worker_id=row.worker_id,
        provider_name=row.provider_name,
        policy_kind=row.policy_kind,
        policy_number_masked=row.policy_number_masked,
        terms_reference=row.terms_reference,
        official_contact=row.official_contact,
        effective_from=row.effective_from,
        effective_to=row.effective_to,
        coverage_amount=row.coverage_amount,
        currency=row.currency,
        eligibility_note=row.eligibility_note,
        exclusions_reference=row.exclusions_reference,
        source_status=row.source_status,
        duplicate_group_key=row.duplicate_group_key,
        expiry_status=_expiry_status(row.effective_to, ref_date),
        created_at=utc(row.created_at),
    )


def _claim_to_out(row: InsuranceClaim) -> InsuranceClaimOut:
    return InsuranceClaimOut(
        id=row.id,
        worker_id=row.worker_id,
        policy_id=row.policy_id,
        idempotency_key=row.idempotency_key,
        incident_date=row.incident_date,
        claim_type=row.claim_type,
        claimed_amount=row.claimed_amount,
        currency=row.currency,
        status=row.status,
        checklist=list(row.checklist_json or []),
        evidence_ids=list(row.evidence_ids_json or []),
        partner_submission_consented=row.partner_submission_consented,
        grievance_ticket_id=row.grievance_ticket_id,
        provider_mode=row.provider_mode,
        disclaimer=row.disclaimer,
        created_at=utc(row.created_at),
    )


def create_policy(
    db: Session,
    *,
    worker: Worker,
    payload: InsurancePolicyCreate,
) -> InsurancePolicyOut:
    if payload.effective_from > payload.effective_to:
        raise HTTPException(status_code=422, detail="effective_from must precede effective_to")

    now = utcnow()
    row = InsurancePolicy(
        id=uuid.uuid4(),
        worker_id=worker.id,
        provider_name=payload.provider_name.strip(),
        policy_kind=payload.policy_kind,
        policy_number_masked=payload.policy_number_masked.strip(),
        terms_reference=payload.terms_reference.strip(),
        official_contact=payload.official_contact.strip(),
        effective_from=payload.effective_from,
        effective_to=payload.effective_to,
        coverage_amount=quantize_money(payload.coverage_amount),
        currency=payload.currency.strip().upper(),
        eligibility_note=payload.eligibility_note.strip(),
        exclusions_reference=payload.exclusions_reference.strip(),
        source_status=payload.source_status,
        duplicate_group_key=payload.duplicate_group_key.strip().lower(),
        created_at=now,
    )
    db.add(row)
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="insurance_policy_recorded",
        resource_type="insurance_policy",
        resource_id=str(row.id),
        event_metadata={"policy_kind": row.policy_kind, "source_status": row.source_status},
    )
    db.commit()
    db.refresh(row)
    return _policy_to_out(row, now.astimezone(KOLKATA).date())


def get_coverage_inventory(
    db: Session,
    *,
    worker: Worker,
    as_of_date: date | None = None,
) -> CoverageInventoryOut:
    ref_date = as_of_date or utcnow().astimezone(KOLKATA).date()
    rows = db.scalars(
        select(InsurancePolicy)
        .where(InsurancePolicy.worker_id == worker.id)
        .order_by(InsurancePolicy.effective_to.desc(), InsurancePolicy.id)
    ).all()

    policies = [_policy_to_out(r, ref_date) for r in rows]

    active_by_group: dict[str, list[InsurancePolicyOut]] = defaultdict(list)
    for p in policies:
        if p.expiry_status != "expired":
            active_by_group[p.duplicate_group_key].append(p)

    dup_warnings: list[str] = []
    for key, group in active_by_group.items():
        if len(group) > 1:
            names = ", ".join(p.provider_name for p in group)
            dup_warnings.append(
                f"Potential duplicate coverage in '{key}': {len(group)} overlapping policies ({names})."
            )

    discovery = [
        BenefitDiscoveryItem(
            key="eshram_pmsby_accident",
            title="e-Shram / PMSBY Accidental Insurance Reference",
            category="government_scheme",
            source_status="unverified_benefit",
            eligibility_note="Registered unorganized / gig workers meeting official portal criteria; check enrollment directly.",
            official_channel="https://eshram.gov.in",
            auto_enrolled=False,
        ),
        BenefitDiscoveryItem(
            key="platform_shift_accident",
            title="Delivery Partner On-Duty Accident Cover",
            category="platform_employer",
            source_status="unverified_benefit",
            eligibility_note="Varies by active shift status and platform terms; verify policy PDF in partner app.",
            official_channel="Official platform partner support desk",
            auto_enrolled=False,
        ),
    ]

    return CoverageInventoryOut(
        worker_id=worker.id,
        policies=policies,
        duplicate_coverage_warnings=dup_warnings,
        benefit_discovery=discovery,
        safety_notice=SAFETY_NOTICE,
    )


def create_or_replay_claim(
    db: Session,
    *,
    worker: Worker,
    payload: ClaimDraftRequest,
) -> tuple[InsuranceClaimOut, bool]:
    """Create a claim draft/sandbox submission idempotently (no duplicate claims on retry)."""
    existing = db.scalar(
        select(InsuranceClaim).where(
            InsuranceClaim.worker_id == worker.id,
            InsuranceClaim.idempotency_key == payload.idempotency_key,
        )
    )
    if existing is not None:
        return _claim_to_out(existing), False

    policy = db.scalar(
        select(InsurancePolicy).where(
            InsurancePolicy.id == payload.policy_id,
            InsurancePolicy.worker_id == worker.id,
        )
    )
    if policy is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance policy not found")

    if payload.evidence_ids:
        if not payload.evidence_consent_confirmed:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Explicit consent is required to attach evidence records to a claim.",
            )
        owned_evidence = set(
            db.scalars(
                select(FinancialEvidence.id).where(
                    FinancialEvidence.worker_id == worker.id,
                    FinancialEvidence.id.in_(payload.evidence_ids),
                    FinancialEvidence.redacted_at.is_(None),
                )
            ).all()
        )
        if len(owned_evidence) != len(set(payload.evidence_ids)):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="One or more evidence records were not found or were redacted.",
            )

    if payload.submit_to_partner and not payload.partner_submission_consented:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Separate partner submission consent is required before sending a sandbox claim.",
        )

    claim_status = "partner_review_disabled" if payload.submit_to_partner else "checklist_ready"
    checklist = [
        f"Confirm policy active status for incident date {payload.incident_date.isoformat()} ({policy.terms_reference}).",
        "Attach medical/repair receipt and official trip/shift summary (with consent).",
        f"Contact official desk: {policy.official_contact}.",
    ]
    now = utcnow()
    row = InsuranceClaim(
        id=uuid.uuid4(),
        worker_id=worker.id,
        policy_id=policy.id,
        idempotency_key=payload.idempotency_key,
        incident_date=payload.incident_date,
        claim_type=payload.claim_type.strip(),
        claimed_amount=quantize_money(payload.claimed_amount),
        currency=payload.currency.strip().upper(),
        status=claim_status,
        checklist_json=checklist,
        evidence_ids_json=[str(eid) for eid in payload.evidence_ids],
        partner_submission_consented=payload.partner_submission_consented,
        grievance_ticket_id=None,
        provider_mode="sandbox_simulated",
        disclaimer=CLAIM_DISCLAIMER,
        created_at=now,
    )
    db.add(row)
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="insurance_claim_recorded",
        resource_type="insurance_claim",
        resource_id=str(row.id),
        event_metadata={"status": row.status, "provider_mode": row.provider_mode},
    )
    db.commit()
    db.refresh(row)
    return _claim_to_out(row), True


def list_claims(db: Session, *, worker: Worker) -> list[InsuranceClaimOut]:
    rows = db.scalars(
        select(InsuranceClaim)
        .where(InsuranceClaim.worker_id == worker.id)
        .order_by(InsuranceClaim.created_at.desc(), InsuranceClaim.id)
        .limit(25)
    ).all()
    return [_claim_to_out(r) for r in rows]


def escalate_claim_grievance(
    db: Session,
    *,
    worker: Worker,
    claim_id: uuid.UUID,
) -> InsuranceClaimOut:
    row = db.scalar(
        select(InsuranceClaim).where(
            InsuranceClaim.id == claim_id,
            InsuranceClaim.worker_id == worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Insurance claim not found")
    if row.grievance_ticket_id is None:
        ticket_id = f"CLM-GRV-{uuid.uuid4().hex[:8].upper()}"
        row.grievance_ticket_id = ticket_id
        row.status = "escalated_grievance"
        record_audit_event(
            db,
            worker_id=worker.id,
            actor_type="worker",
            event_type="insurance_claim_grievance_escalated",
            resource_type="insurance_claim",
            resource_id=str(row.id),
            event_metadata={"grievance_ticket_id": ticket_id},
        )
        db.commit()
        db.refresh(row)
    return _claim_to_out(row)
