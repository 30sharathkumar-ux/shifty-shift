"""Phase 18 Credit Readiness & Sandbox Partner Workflow service.

Provides documented income variability and affordability information without
scoring protected traits, reading unrelated inbox content, promising approvals,
or originating real loans.
"""

from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
import uuid

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.ledger import IncomePassport, PartnerApplication
from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.models.tables import ConsentRecord, Earning, Expense, Obligation, Worker, utcnow
from app.schemas.credit import (
    CreditReadinessOut,
    PartnerApplicationOut,
    PartnerApplicationRequest,
)
from app.services.audit import record_audit_event
from app.services.financial_engine import quantize_money

DISCLOSURE_VERSION = "bfsi-disclosure-v1"


def assess_credit_readiness(
    db: Session,
    *,
    worker: Worker,
    currency: str = "INR",
    as_of_date: date | None = None,
) -> CreditReadinessOut:
    expected_currency = currency.strip().upper()
    ref_date = as_of_date or utcnow().astimezone(KOLKATA).date()
    window_start = ref_date - timedelta(days=29)
    horizon_end = ref_date + timedelta(days=29)

    earnings = db.scalars(
        select(Earning).where(Earning.worker_id == worker.id, Earning.currency == expected_currency)
    ).all()
    expenses = db.scalars(
        select(Expense).where(Expense.worker_id == worker.id, Expense.currency == expected_currency)
    ).all()
    obligations = db.scalars(
        select(Obligation).where(Obligation.worker_id == worker.id, Obligation.currency == expected_currency)
    ).all()

    daily_net: dict[date, Decimal] = defaultdict(lambda: Decimal("0.00"))
    earned_net_30d = Decimal("0.00")
    verified_count = 0
    total_recent_earnings = 0

    for e in earnings:
        d = utc(e.earned_at).astimezone(KOLKATA).date()
        if window_start <= d <= ref_date:
            net_d = max(
                Decimal("0.00"),
                e.gross_amount + e.incentive_amount + e.tip_amount - e.deduction_amount,
            )
            daily_net[d] += net_d
            earned_net_30d += net_d
            total_recent_earnings += 1
            if e.data_provenance in {"imported", "partner_verified"}:
                verified_count += 1

    work_costs_30d = Decimal("0.00")
    for x in expenses:
        d = utc(x.spent_at).astimezone(KOLKATA).date()
        if x.expense_type == "work_related" and window_start <= d <= ref_date:
            work_costs_30d += x.amount

    net_work_30d = quantize_money(earned_net_30d - work_costs_30d)

    essential_30d = Decimal("0.00")
    for ob in obligations:
        if ob.is_essential and ob.status in {"upcoming", "overdue"} and ob.due_date <= horizon_end:
            essential_30d += ob.amount
    essential_30d = quantize_money(essential_30d)
    surplus = quantize_money(net_work_30d - essential_30d)

    active_days = len(daily_net)
    if active_days > 0:
        vals = list(daily_net.values())
        d_min = quantize_money(min(vals))
        d_max = quantize_money(max(vals))
        d_avg = sum(vals, Decimal("0.00")) / Decimal(active_days)
        spread_pct = (
            quantize_money(((d_max - d_min) / d_avg) * Decimal("100.00"))
            if d_avg > Decimal("0.00")
            else None
        )
    else:
        d_min = None
        d_max = None
        spread_pct = None

    verified_pct = (
        quantize_money((Decimal(verified_count) / Decimal(total_recent_earnings)) * Decimal("100.00"))
        if total_recent_earnings > 0
        else Decimal("0.00")
    )

    if active_days < 5 or net_work_30d <= Decimal("0.00"):
        band = "deficit_or_insufficient"
    elif surplus >= Decimal("1500.00"):
        band = "surplus_recorded"
    elif surplus >= Decimal("0.00"):
        band = "tight_margin"
    else:
        band = "deficit_or_insufficient"

    missing_evidence: list[str] = []
    if active_days < 14:
        missing_evidence.append(f"Only {active_days} active earning day(s) recorded in the last 30 days.")
    if verified_pct < Decimal("50.00"):
        missing_evidence.append("Less than 50% of recent earnings carry imported or partner-verified provenance.")
    if work_costs_30d == Decimal("0.00"):
        missing_evidence.append("No work-related expenses recorded in the last 30 days; net surplus may be overstated.")
    if essential_30d == Decimal("0.00"):
        missing_evidence.append("No upcoming essential obligations (rent/EMI) recorded for affordability checking.")

    has_passport = db.scalar(
        select(IncomePassport.id)
        .where(IncomePassport.worker_id == worker.id, IncomePassport.revoked_at.is_(None))
        .limit(1)
    )
    if has_passport is None:
        missing_evidence.append("No active Worker Income Passport has been generated yet.")

    assumptions = [
        f"30-day affordability window: {window_start.isoformat()} to {ref_date.isoformat()} (Asia/Kolkata).",
        "Affordability reflects recorded net work earnings minus upcoming 30-day essential obligations only.",
        "ShiftShield never promotes borrowing as a default solution for cash shortfalls.",
        "Live credit underwriting and loan origination remain disabled until authorized partner integration.",
    ]

    return CreditReadinessOut(
        worker_id=worker.id,
        currency=expected_currency,
        is_synthetic=worker.is_synthetic,
        live_lending_enabled=False,
        disclosure_version=DISCLOSURE_VERSION,
        net_work_earnings_30d=net_work_30d,
        essential_obligations_30d=essential_30d,
        estimated_monthly_surplus=surplus,
        active_days_30d=active_days,
        daily_income_min=d_min,
        daily_income_max=d_max,
        income_variability_spread_pct=spread_pct,
        verified_record_pct=verified_pct,
        affordability_band=band,
        missing_evidence=missing_evidence,
        transparent_assumptions=assumptions,
        prohibited_inputs_note=(
            "Excludes unrelated inbox/SMS messages and protected demographic traits; "
            "ShiftShield does not generate hidden credit scores."
        ),
        partner_decision_attribution=(
            "Any formal eligibility or lending decision belongs exclusively to an authorized regulated partner, not ShiftShield."
        ),
    )


def submit_sandbox_partner_application(
    db: Session,
    *,
    worker: Worker,
    req: PartnerApplicationRequest,
) -> PartnerApplicationOut:
    if not req.separate_consent_confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Separate explicit credit-readiness sharing consent is required before submitting.",
        )
    if not req.disclosure_acknowledged:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Worker must acknowledge the sandbox disclosure and non-approval notice.",
        )

    if req.passport_id is not None:
        passport = db.scalar(
            select(IncomePassport).where(
                IncomePassport.id == req.passport_id,
                IncomePassport.worker_id == worker.id,
            )
        )
        if passport is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Income passport not found")
        if passport.revoked_at is not None or utc(passport.expires_at) <= utcnow():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Selected Income Passport is revoked or expired.",
            )

    readiness = assess_credit_readiness(db, worker=worker, currency=req.currency)
    now = utcnow()
    consent = ConsentRecord(
        id=uuid.uuid4(),
        worker_id=worker.id,
        data_source=f"partner_credit:{req.partner_name.strip()}",
        purpose=f"sandbox_credit_readiness:{req.product_type}",
        data_categories=["income_passport_summary", "recorded_affordability_band"],
        consent_status="granted",
        granted_at=now,
    )
    db.add(consent)
    db.flush()

    app_id = uuid.uuid4()
    attribution = (
        f"Sandbox simulation only for {req.partner_name.strip()}. Live underwriting is disabled; "
        "no real loan was originated or approved."
    )
    row = PartnerApplication(
        id=app_id,
        worker_id=worker.id,
        product_type=req.product_type,
        partner_name=req.partner_name.strip(),
        provider_mode="sandbox_disabled_live",
        consent_record_id=consent.id,
        passport_id=req.passport_id,
        requested_amount=quantize_money(req.requested_amount),
        currency=req.currency.strip().upper(),
        disclosure_version=DISCLOSURE_VERSION,
        status="partner_review_disabled",
        partner_attribution_note=attribution,
        affordability_snapshot_json=readiness.model_dump(mode="json"),
        created_at=now,
        withdrawn_at=None,
    )
    db.add(row)
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="partner_application_sandbox_submitted",
        resource_type="partner_application",
        resource_id=str(app_id),
        event_metadata={
            "product_type": row.product_type,
            "provider_mode": row.provider_mode,
            "disclosure_version": row.disclosure_version,
        },
    )
    db.commit()
    db.refresh(row)
    return _to_out(row)


def list_partner_applications(db: Session, *, worker: Worker) -> list[PartnerApplicationOut]:
    rows = db.scalars(
        select(PartnerApplication)
        .where(PartnerApplication.worker_id == worker.id)
        .order_by(PartnerApplication.created_at.desc())
        .limit(25)
    ).all()
    return [_to_out(r) for r in rows]


def withdraw_partner_application(
    db: Session,
    *,
    worker: Worker,
    application_id: uuid.UUID,
) -> PartnerApplicationOut:
    row = db.scalar(
        select(PartnerApplication).where(
            PartnerApplication.id == application_id,
            PartnerApplication.worker_id == worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Partner application not found")
    if row.status != "withdrawn":
        now = utcnow()
        row.status = "withdrawn"
        row.withdrawn_at = now
        if row.consent_record_id is not None:
            consent = db.get(ConsentRecord, row.consent_record_id)
            if consent is not None and consent.worker_id == worker.id:
                consent.consent_status = "revoked"
                consent.revoked_at = now
        record_audit_event(
            db,
            worker_id=worker.id,
            actor_type="worker",
            event_type="partner_application_withdrawn",
            resource_type="partner_application",
            resource_id=str(row.id),
        )
        db.commit()
        db.refresh(row)
    return _to_out(row)


def _to_out(row: PartnerApplication) -> PartnerApplicationOut:
    return PartnerApplicationOut(
        id=row.id,
        worker_id=row.worker_id,
        product_type=row.product_type,
        partner_name=row.partner_name,
        provider_mode=row.provider_mode,
        consent_record_id=row.consent_record_id,
        passport_id=row.passport_id,
        requested_amount=row.requested_amount,
        currency=row.currency,
        disclosure_version=row.disclosure_version,
        status=row.status,
        partner_attribution_note=row.partner_attribution_note,
        affordability_snapshot_json=row.affordability_snapshot_json,
        created_at=utc(row.created_at),
        withdrawn_at=utc(row.withdrawn_at) if row.withdrawn_at else None,
    )
