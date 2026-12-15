"""Trust & Grievance Handling + 4-Pillar Gig Worker BFSI Bundle service."""

from datetime import datetime, timezone
from decimal import Decimal
from hashlib import sha256

from fastapi import HTTPException
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.tables import (
    AuditEvent,
    ConsentRecord,
    Earning,
    Expense,
    Obligation,
    SavingsGoal,
    Worker,
)
from app.schemas.safety import (
    BFSIBundlePillar,
    GigWorkerBFSIBundleResponse,
    GrievanceCreateRequest,
    GrievanceTicketOut,
)
from app.schemas.settlements import Draft
from app.services.audit import record_audit_event
from app.services.financial_engine import (
    EarningRecordInput,
    ExpenseRecordInput,
    ObligationInput,
    ReserveInput,
    calculate_net_earnings_summary,
    quantize_money,
)
from app.services.income_shock import DailyEarningPoint, ShockObligationPoint, evaluate_income_shock


def _grievance_sla_and_steps(category: str) -> tuple[str, str, list[str]]:
    if category in ("scam_report", "unauthorized_debit"):
        return (
            "escalated_npci_1930",
            "Immediate — Fraud & Cybercrime Escalation (1930)",
            [
                "Call National Cybercrime Helpline 1930 or report at https://cybercrime.gov.in/.",
                "Freeze UPI/Paytm wallet session inside official app Help & Security settings.",
                "Never share OTP, UPI PIN, or install screen-sharing apps for any callback.",
            ],
        )
    if category == "payout_delay":
        return (
            "open_under_review",
            "24 hours (Paytm / Partner Payout Settlement SLA)",
            [
                "Cross-check UTR / partner reference ID in your Paytm Payout Adapter history.",
                "Track settlement state progression (initiated -> success/reversed) inside ShiftShield.",
                "If reversed, retry only after verifying bank/UPI handle inside official partner app.",
            ],
        )
    return (
        "open_under_review",
        "48 hours (Partner Fee / Grievance Resolution SLA)",
        [
            "Retain screenshot/CSV proof inside ShiftShield Ledger for verification.",
            "Escalation ticket logged immutably in your ShiftShield Audit Trail.",
        ],
    )


def file_grievance_ticket(
    db: Session,
    *,
    worker: Worker,
    payload: GrievanceCreateRequest,
) -> GrievanceTicketOut:
    """Create a persistent, tamper-evident grievance/dispute ticket in AuditEvent."""
    ticket_id = f"GRV-{uuid.uuid4().hex[:6].upper()}"
    status_val, sla_window, next_steps = _grievance_sla_and_steps(payload.category)
    created_at = datetime.now(timezone.utc)
    amt_str = str(quantize_money(payload.disputed_amount)) if payload.disputed_amount is not None else None

    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="grievance_filed",
        resource_type="grievance",
        resource_id=ticket_id,
        event_metadata={
            "ticket_id": ticket_id,
            "category": payload.category,
            "subject": payload.subject,
            "description": payload.description,
            "disputed_amount": amt_str,
            "provider_reference": payload.provider_reference,
            "status": status_val,
            "sla_window": sla_window,
            "next_steps": next_steps,
        },
    )
    db.commit()

    return GrievanceTicketOut(
        ticket_id=ticket_id,
        worker_id=worker.id,
        category=payload.category,
        subject=payload.subject,
        description=payload.description,
        disputed_amount=Decimal(amt_str) if amt_str is not None else None,
        provider_reference=payload.provider_reference,
        status=status_val,
        sla_window=sla_window,
        next_steps=next_steps,
        created_at=created_at,
    )


def settlement_draft_open(db, worker_id, ticket_id):
    if not ticket_id:
        return False
    return db.scalar(select(AuditEvent.id).where(
        AuditEvent.worker_id == worker_id, AuditEvent.resource_type == "grievance",
        AuditEvent.resource_id == ticket_id, AuditEvent.event_type == "grievance_resolved",
    ).limit(1)) is None


def preview_settlement_draft(settlement):
    if Decimal(settlement.difference) == 0 or settlement.status == "reversed":
        raise HTTPException(409, "This settlement has no open payment difference for review")
    subject = "Request to review a platform settlement"
    timing = (
        f"The due date has passed by {settlement.days_past_due} calendar day(s)."
        if settlement.days_past_due else "The due date has not passed."
    )
    description = (
        f"The recorded settlement expects INR {settlement.expected} by {settlement.due_date.isoformat()}. "
        f"As of {settlement.as_of_date.isoformat()}, the linked receipts total INR {settlement.received} "
        f"and linked reversals total INR {settlement.reversed_amount}. "
        f"The difference (expected less net received) is INR {settlement.difference}. {timing} "
        "Please confirm the payout schedule and explain any documented adjustments."
    )
    draft = Draft(settlement_id=settlement.id, snapshot="", subject=subject, description=description,
        next_authorized_contact="Open Payouts or Payments Help in your platform's official worker app.",
        earning_id=settlement.earning_id, receipt_ids=[item.transaction_id for item in settlement.receipts],
        reversal_ids=[item.transaction_id for item in settlement.reversals])
    # Include the exact payment allocation and terms revision in the preview.
    draft.snapshot = sha256(settlement.model_dump_json(exclude={"history"}).encode()).hexdigest()
    return draft


def save_settlement_draft(db, worker, settlement, draft, payload, difference):
    if not payload.confirmed:
        raise HTTPException(422, "Confirm the complaint draft")
    if settlement_draft_open(db, worker.id, settlement.grievance_id):
        raise HTTPException(409, "Resolve the existing draft before saving another")
    if payload.snapshot != draft.snapshot:
        raise HTTPException(409, "Review the updated complaint draft")
    ticket = "GRV-" + uuid.uuid4().hex.upper()
    settlement.grievance_id = ticket
    settlement.version += 1
    record_audit_event(db, worker_id=worker.id, actor_type="worker", resource_type="grievance",
        resource_id=ticket, event_type="grievance_filed", event_metadata={
            "ticket_id": ticket, "category": "payout_delay", "subject": draft.subject,
            "description": draft.description, "disputed_amount": str(abs(Decimal(difference))),
            "status": "saved_draft", "sla_window": "Check the platform's published response times",
            "settlement_id": str(settlement.id), "next_authorized_contact": draft.next_authorized_contact,
            "next_steps": [draft.next_authorized_contact, "Review your evidence before sharing it yourself."],
            "evidence": {"earning_id": str(draft.earning_id),
                         "receipt_ids": [str(item) for item in draft.receipt_ids],
                         "reversal_ids": [str(item) for item in draft.reversal_ids]},
        })
    db.flush()
    return ticket


def list_grievance_tickets(db: Session, *, worker_id: uuid.UUID) -> list[GrievanceTicketOut]:
    """Return all grievance tickets for the worker with current resolved/open status."""
    events = db.scalars(
        select(AuditEvent)
        .where(
            AuditEvent.worker_id == worker_id,
            AuditEvent.resource_type == "grievance",
        )
        .order_by(AuditEvent.created_at.asc())
    ).all()

    tickets: dict[str, GrievanceTicketOut] = {}
    for ev in events:
        meta = ev.event_metadata or {}
        tid = str(meta.get("ticket_id") or ev.resource_id or "")
        if not tid:
            continue
        if ev.event_type == "grievance_filed":
            amt_raw = meta.get("disputed_amount")
            tickets[tid] = GrievanceTicketOut(
                ticket_id=tid,
                worker_id=worker_id,
                category=str(meta.get("category", "other")),
                subject=str(meta.get("subject", "Grievance")),
                description=str(meta.get("description", "")),
                disputed_amount=Decimal(str(amt_raw)) if amt_raw is not None else None,
                provider_reference=meta.get("provider_reference"),
                status=str(meta.get("status", "open_under_review")),
                sla_window=str(meta.get("sla_window", "48 hours")),
                next_steps=list(meta.get("next_steps") or []),
                created_at=ev.created_at,
                settlement_id=meta.get("settlement_id"),
                next_authorized_contact=meta.get("next_authorized_contact"),
                settlement_evidence=meta.get("evidence") if meta.get("settlement_id") else None,
            )
        elif ev.event_type == "grievance_resolved" and tid in tickets:
            tickets[tid].status = "resolved"

    return list(reversed(list(tickets.values())))


def resolve_grievance_ticket(
    db: Session,
    *,
    worker: Worker,
    ticket_id: str,
) -> GrievanceTicketOut | None:
    """Mark a worker-owned grievance ticket resolved via an audit event."""
    from app.services.reconciliation import serialize

    serialize(db, worker.id)
    existing = list_grievance_tickets(db, worker_id=worker.id)
    target = next((t for t in existing if t.ticket_id == ticket_id), None)
    if target is None:
        return None
    if target.status != "resolved":
        record_audit_event(
            db,
            worker_id=worker.id,
            actor_type="worker",
            event_type="grievance_resolved",
            resource_type="grievance",
            resource_id=ticket_id,
            event_metadata={"ticket_id": ticket_id, "status": "resolved"},
        )
        db.commit()
        target.status = "resolved"
    return target


def build_gig_worker_bfsi_bundle(db: Session, *, worker: Worker) -> GigWorkerBFSIBundleResponse:
    """Compute a transparent 4-pillar Gig Worker BFSI bundle (Payments, Credit Readiness, Shock Protection, Savings)."""
    earnings = db.scalars(
        select(Earning).options(selectinload(Earning.source)).where(Earning.worker_id == worker.id)
    ).all()
    expenses = db.scalars(select(Expense).where(Expense.worker_id == worker.id)).all()
    obligations = db.scalars(select(Obligation).where(Obligation.worker_id == worker.id)).all()
    reserves = db.scalars(select(SavingsGoal).where(SavingsGoal.worker_id == worker.id)).all()
    consents = db.scalars(select(ConsentRecord).where(ConsentRecord.worker_id == worker.id)).all()
    audit_count = len(
        db.scalars(select(AuditEvent.id).where(AuditEvent.worker_id == worker.id)).all()
    )
    grievances = list_grievance_tickets(db, worker_id=worker.id)
    open_grievances = sum(1 for g in grievances if g.status != "resolved")

    summary = calculate_net_earnings_summary(
        worker_id=worker.id,
        earnings=[
            EarningRecordInput(
                source_id=r.source_id,
                source_name=r.source.source_name,
                work_category=r.source.work_category,
                gross_amount=r.gross_amount,
                incentive_amount=r.incentive_amount,
                tip_amount=r.tip_amount,
                deduction_amount=r.deduction_amount,
                currency=r.currency,
                verification_status=r.verification_status,
                data_provenance=r.data_provenance,
            )
            for r in earnings
        ],
        expenses=[
            ExpenseRecordInput(
                category=x.category,
                amount=x.amount,
                currency=x.currency,
                expense_type=x.expense_type,
            )
            for x in expenses
        ],
        obligations=[
            ObligationInput(
                amount=o.amount,
                currency=o.currency,
                is_essential=o.is_essential,
                status=o.status,
            )
            for o in obligations
        ],
        reserves=[ReserveInput(target_amount=g.target_amount, currency=g.currency) for g in reserves],
        is_synthetic_profile=worker.is_synthetic,
    )

    shock = evaluate_income_shock(
        worker_id=worker.id,
        earnings=[
            DailyEarningPoint(
                earned_date=r.earned_at.date(),
                net_of_deductions_amount=max(
                    Decimal("0.00"),
                    r.gross_amount + r.incentive_amount + r.tip_amount - r.deduction_amount,
                ),
                currency=r.currency,
            )
            for r in earnings
        ],
        obligations=[
            ShockObligationPoint(
                id=o.id,
                title=o.title,
                category=o.category,
                amount=o.amount,
                currency=o.currency,
                due_date=o.due_date,
                is_essential=o.is_essential,
                status=o.status,
            )
            for o in obligations
        ],
        drop_threshold_pct=worker.shock_drop_threshold_pct,
        obligation_horizon_days=worker.obligation_horizon_days,
        is_synthetic_profile=worker.is_synthetic,
    )

    # 1. Payments pillar
    payments_badge = "ACTIVE LEDGER" if earnings else "NEEDS DATA"
    payments_pillar = BFSIBundlePillar(
        key="payments",
        title="1. Payments & Settlement Trust",
        status_badge=payments_badge,
        primary_metric=f"₹{summary.net_work_earnings} Net Take-Home",
        summary=(
            f"Multi-source payouts across {len(summary.source_breakdown)} platform(s) tracked alongside "
            f"₹{summary.upcoming_essential_obligations} upcoming essential bills and Paytm sandbox settlement tracking."
        ),
        action_hint="Say 'Open Profile' to simulate Paytm settlement or 'Open Bills' to check due dates.",
    )

    # 2. Credit Readiness Passport (educational consistency summary — NO loan underwriting)
    verified_count = sum(1 for r in earnings if r.data_provenance in ("imported", "partner_verified"))
    total_earn_rows = len(earnings)
    verified_pct = int(round((verified_count / total_earn_rows) * 100)) if total_earn_rows else 0
    credit_badge = (
        "STRONG CASH-FLOW RECORD"
        if total_earn_rows >= 5 and shock.status != "alert_triggered"
        else ("BUILDING RECORD" if total_earn_rows > 0 else "INSUFFICIENT DATA")
    )
    credit_pillar = BFSIBundlePillar(
        key="credit_readiness",
        title="2. Credit Readiness Passport",
        status_badge=credit_badge,
        primary_metric=f"{verified_pct}% CSV/Verified Records · {len(summary.source_breakdown)} Sources",
        summary=(
            f"{total_earn_rows} recorded payout entries with ₹{summary.net_work_earnings} net take-home. "
            "Exportable income proof summary for authorized lenders — not a loan approval or credit underwriting decision."
        ),
        action_hint="Say 'Open History' to export your verified income summary.",
    )

    # 3. Insurance & Shock Protection pillar
    reserve_cur = sum((g.current_amount for g in reserves), Decimal("0.00"))
    reserve_tgt = sum((g.target_amount for g in reserves), Decimal("0.00"))
    avg_daily_cost = (
        quantize_money(summary.recorded_work_expenses / Decimal(max(1, len({x.spent_at.date() for x in expenses}))))
        if expenses
        else Decimal("200.00")
    )
    buffer_days = int(reserve_cur // max(Decimal("1.00"), avg_daily_cost)) if avg_daily_cost > 0 else 0
    ins_badge = "ALERT ACTIVE" if shock.status == "alert_triggered" else "PROTECTED WATCH"
    insurance_pillar = BFSIBundlePillar(
        key="insurance_protection",
        title="3. Insurance & Shock Protection",
        status_badge=ins_badge,
        primary_metric=f"{buffer_days}d Fuel/Cost Buffer · {shock.status.replace('_', ' ').upper()}",
        summary=(
            f"Income Shock Radar compares recent daily average ({shock.recent_daily_avg or 'N/A'} INR) "
            f"against baseline ({shock.baseline_daily_avg or 'N/A'} INR) with 30-day Digital Twin stress modeling."
        ),
        action_hint="Say 'Open Digital Twin' to stress-test 3 days off or vehicle repair.",
    )

    # 4. Savings & Micro-Reserve pillar
    pct = int(min(Decimal("100"), (reserve_cur / reserve_tgt * Decimal("100")))) if reserve_tgt > 0 else 0
    savings_badge = "ON TRACK" if pct >= 50 else ("STARTED" if reserve_tgt > 0 else "SET GOAL")
    savings_pillar = BFSIBundlePillar(
        key="savings",
        title="4. Micro-Savings & Emergency Buffer",
        status_badge=savings_badge,
        primary_metric=f"₹{quantize_money(reserve_cur)} / ₹{quantize_money(reserve_tgt)} ({pct}%)",
        summary=(
            f"{len(reserves)} active emergency goal(s) ring-fenced inside Safe-to-Spend so essential rent "
            "and rainy-day buffers stay separated from daily fuel spend."
        ),
        action_hint="Say 'Set emergency reserve 5000' to add a micro-savings target.",
    )

    granted_consents = sum(1 for c in consents if c.consent_status == "granted")
    trust_summary = (
        f"Active Consents: {granted_consents}/{len(consents)} · Audit Trail Events: {audit_count} · "
        f"Open Grievances: {open_grievances} · ScamShield Active"
    )

    return GigWorkerBFSIBundleResponse(
        worker_id=worker.id,
        worker_name=worker.name or worker.external_auth_id,
        currency="INR",
        trust_score_summary=trust_summary,
        open_grievances_count=open_grievances,
        pillars=[payments_pillar, credit_pillar, insurance_pillar, savings_pillar],
        disclaimer=(
            "Deterministic summary built from your recorded ShiftShield data. Educational & planning use only — "
            "not regulated loan underwriting, insurance policy issuance, or investment advice."
        ),
    )
