"""Read expected and received settlement amounts without posting new money."""

from datetime import datetime
from decimal import Decimal
from itertools import islice
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from app.models.ledger import CanonicalTransaction as Tx, PlatformSettlement as Settlement, SettlementReversal
from app.models.ledger import TransactionCandidate as Candidate
from app.models.ledger_backfill_v1 import KOLKATA, ZERO, utc
from app.models.tables import AuditEvent, IncomeSource, utcnow
from app.schemas import settlements as wire
from app.schemas.reconciliation import Allocate
from app.services import inbox, reconciliation
from app.services.audit import record_audit_event


def expected_capacity(db, tx, base):
    if tx.economic_type != "earning":
        return base
    expected = db.scalar(select(Settlement.expected).where(
        Settlement.worker_id == tx.worker_id, Settlement.earning_id == tx.id,
    ))
    return max(base, expected) if expected is not None else base


def require_receipts_cover_reversals(db, worker_id, earning_id, total):
    reversed_total = db.scalar(select(func.sum(SettlementReversal.amount)).join(
        Settlement, (Settlement.worker_id == SettlementReversal.worker_id)
        & (Settlement.id == SettlementReversal.settlement_id),
    ).where(Settlement.worker_id == worker_id, Settlement.earning_id == earning_id)) or ZERO
    if reversed_total > total:
        raise HTTPException(409, "Release reversal links before removing the related receipts")


def reversal_in_use(db, worker_id, transaction_id):
    return db.scalar(select(SettlementReversal.transaction_id).where(
        SettlementReversal.worker_id == worker_id, SettlementReversal.transaction_id == transaction_id,
    ).limit(1)) is not None


def statement(row):
    if not row or not row.evidence.available:
        return None
    parts = row.breakdown or {}
    if row.evidence.parser_version.startswith("document-") and parts.get("settlement"):
        return parts
    return None


def file_terms(row):
    parts = statement(row)
    if not parts:
        return None, None
    fields = parts["settlement"]
    amount = fields.get("expected_payout")
    if amount is None:
        amount = row.amount - Decimal(parts["deduction_amount"])
    raw_due = fields.get("expected_payout_at")
    if raw_due is None:
        return Decimal(amount), None
    return Decimal(amount), datetime.fromisoformat(raw_due).astimezone(KOLKATA).date()


def original_statement(db, worker, tx):
    rows = reconciliation.members(db, worker.id, tx.id)
    candidates = [row for row in rows if statement(row)]
    return min(candidates, key=lambda row: (utc(row.evidence.observed_at), row.id), default=None)


def compare_components(original, revised):
    before, after = statement(original), statement(revised)
    if before is None or after is None:
        return []
    # Delivery statements enter this path only after the labeled components
    # are present. The earning projection rolls bonuses into incentives.
    def incentives(parts):
        return Decimal(parts["incentive_amount"]) - Decimal(parts["settlement"]["bonus_amount"])

    pairs = [
        ("deductions", Decimal(before["deduction_amount"]), Decimal(after["deduction_amount"])),
        ("incentives", incentives(before), incentives(after)),
    ]
    return [wire.Comparison(component=field, expected=money(expected), revised=money(revised_value),
                            difference=money(revised_value - expected))
            for field, expected, revised_value in pairs]


def money(amount):
    return f"{amount:.2f}"


def today():
    return utcnow().astimezone(KOLKATA).date()


def audit(db, settlement, action, **metadata):
    record_audit_event(db, worker_id=settlement.worker_id, actor_type="worker", event_type=action,
                       resource_type="platform_settlement", resource_id=str(settlement.id),
                       event_metadata=metadata)


def options(db, worker, limit, offset):
    tracked = select(Settlement.earning_id).where(Settlement.worker_id == worker.id)
    rows = db.execute(select(Tx, IncomeSource.source_name).join(
        IncomeSource, (Tx.worker_id == IncomeSource.worker_id) & (Tx.source_id == IncomeSource.id),
    ).where(
        Tx.worker_id == worker.id, Tx.economic_type == "earning", Tx.status == "posted", Tx.currency == "INR",
        Tx.provenance.not_in(("estimated", "hypothetical")), Tx.id.not_in(tracked),
        Tx.amount > Tx.deduction_amount,
    ).order_by(Tx.occurred_at.desc(), Tx.id).offset(offset).limit(limit)).all()
    out = []
    for tx, name in rows:
        candidate = original_statement(db, worker, tx)
        expected, due = file_terms(candidate)
        if due is None and tx.payout_at:
            due = utc(tx.payout_at).astimezone(KOLKATA).date()
        out.append(wire.EarningOption(earning_id=tx.id, source_name=name, earned_date=tx.effective_date,
            due_date=due, expected_amount=money(expected if expected is not None else reconciliation.capacity(tx)),
            based_on_statement=candidate is not None))
    return out


def check_earning(tx):
    if (tx.economic_type != "earning" or tx.currency != "INR" or tx.status != "posted"
            or tx.provenance in {"estimated", "hypothetical"}):
        raise HTTPException(409, "Select a posted INR earning")


def create(db, worker, payload):
    tx = inbox.owned(db, worker, Tx, payload.earning_id)
    check_earning(tx)
    expected = Decimal(payload.expected_amount)
    if expected <= ZERO or payload.due_date < tx.effective_date:
        raise HTTPException(422, "Provide a positive expectation and a due date on or after earning")
    candidate = original_statement(db, worker, tx)
    reported, due = file_terms(candidate)
    if reported != expected or (due is not None and due != payload.due_date):
        candidate = None
    settlement = Settlement(id=uuid4(), worker_id=worker.id, earning_id=tx.id, source_id=tx.source_id,
                            original_due_date=payload.due_date, due_date=payload.due_date,
                            original_expected=expected, expected=expected, adjusted=False, version=1,
                            expected_candidate_id=candidate.id if candidate else None, created_at=utcnow())
    db.add(settlement)
    db.flush()
    audit(db, settlement, "tracked", amount=money(expected), due_date=payload.due_date.isoformat(),
          reason="reviewed_statement" if candidate else "worker_recorded_expectation")
    db.flush()
    return settlement


def available_revisions(db, worker, settlement, limit, offset):
    used = select(Settlement.adjustment_candidate_id).where(
        Settlement.worker_id == worker.id, Settlement.adjustment_candidate_id.is_not(None),
    )
    rows = db.scalars(select(Candidate).where(
        Candidate.worker_id == worker.id, Candidate.source_id == settlement.source_id,
        Candidate.review_state == "pending", Candidate.economic_type == "earning", Candidate.id.not_in(used),
    ).order_by(Candidate.occurred_at.desc(), Candidate.id).execution_options(yield_per=100))

    def usable():
        for row in rows:
            expected, due = file_terms(row)
            if expected is not None and not row.validation_errors:
                yield wire.RevisionOption(candidate_id=row.id, observed_at=row.evidence.observed_at,
                                          due_date=due, expected_amount=money(expected))

    with rows:
        return list(islice(usable(), offset, offset + limit))


def adjust(db, worker, settlement, tx, payload, gmail):
    expected = Decimal(payload.expected_amount)
    if payload.due_date < tx.effective_date:
        raise HTTPException(422, "Due date precedes earning date")
    if payload.statement_candidate_id:
        row = inbox.owned(db, worker, Candidate, payload.statement_candidate_id)
        reconciliation.require_member(db, worker, row, gmail)
        if (row.review_state != "pending" or row.economic_type != "earning"
                or row.source_id != settlement.source_id or row.validation_errors):
            raise HTTPException(409, "Select a pending adjustment statement for this source")
        reported, due = file_terms(row)
        if reported != expected or (due is not None and due != payload.due_date):
            raise HTTPException(409, "Adjustment does not match the selected statement")
        # The worker explicitly uses the statement to revise the expectation.
        # Its terminal state keeps it from posting another earning in Inbox.
        row.review_state, row.version = "rejected", 2
        inbox.audit(db, row, "candidate_used_for_settlement_adjustment")
    if (expected, payload.due_date, payload.statement_candidate_id) == (
            settlement.expected, settlement.due_date, settlement.adjustment_candidate_id):
        raise HTTPException(409, "Settlement is unchanged")
    audit(db, settlement, "adjusted", amount=money(expected), due_date=payload.due_date.isoformat(),
          prior_amount=money(settlement.expected), prior_due_date=settlement.due_date.isoformat(),
          reason=payload.reason, statement_candidate_id=str(payload.statement_candidate_id) if payload.statement_candidate_id else None)
    settlement.expected, settlement.due_date, settlement.adjusted = expected, payload.due_date, True
    settlement.adjustment_candidate_id = payload.statement_candidate_id


def reversal_rows(db, settlement):
    return db.execute(select(SettlementReversal, Tx).join(
        Tx, (Tx.worker_id == SettlementReversal.worker_id) & (Tx.id == SettlementReversal.transaction_id),
    ).where(SettlementReversal.worker_id == settlement.worker_id,
            SettlementReversal.settlement_id == settlement.id).order_by(Tx.occurred_at, Tx.id)).all()


def apply_reversal(db, worker, settlement, payload, gmail):
    amount = Decimal(payload.amount)
    tx = (reconciliation.active_tx(db, worker, payload.transaction_id, gmail) if amount
          else inbox.owned(db, worker, Tx, payload.transaction_id))
    if tx.economic_type != "reversal" or tx.direction != "debit" or tx.provenance in {"estimated", "hypothetical"}:
        raise HTTPException(409, "Select a posted debit reversal")
    key = (worker.id, settlement.id, tx.id)
    prior = db.get(SettlementReversal, key)
    if amount == (prior.amount if prior else ZERO):
        raise HTTPException(409, "Reversal link is unchanged")
    if not amount:
        db.delete(prior)
        return
    already = db.scalar(select(func.sum(SettlementReversal.amount)).where(
        SettlementReversal.worker_id == worker.id, SettlementReversal.transaction_id == tx.id,
        SettlementReversal.settlement_id != settlement.id,
    )) or ZERO
    receipts = [value for (earning, _), value in reconciliation.allocations(db, worker.id).items()
                if earning == settlement.earning_id]
    used = sum((link.amount for link, other in reversal_rows(db, settlement) if other.id != tx.id), ZERO)
    if amount + already > tx.amount or amount + used > sum(receipts, ZERO):
        raise HTTPException(409, "Reversal exceeds the payment or settlement amount")
    if prior:
        prior.amount = amount
    else:
        db.add(SettlementReversal(worker_id=worker.id, settlement_id=settlement.id, transaction_id=tx.id, amount=amount))


def apply_update(db, worker, settlement, payload, gmail):
    if payload.version != settlement.version:
        raise HTTPException(409, "Refresh settlement before changing it")
    tx = inbox.owned(db, worker, Tx, settlement.earning_id)
    check_earning(tx)
    if isinstance(payload, wire.Adjustment):
        adjust(db, worker, settlement, tx, payload, gmail)
    elif payload.action == "receipt":
        reconciliation.allocate(db, worker, Allocate(action="allocate", earning_id=tx.id,
            receipt_id=payload.transaction_id, revision=reconciliation.revision(db, worker.id),
            amount=payload.amount), gmail)
        audit(db, settlement, "receipt_linked" if Decimal(payload.amount) else "receipt_released",
              amount=payload.amount, transaction_id=str(payload.transaction_id))
    else:
        apply_reversal(db, worker, settlement, payload, gmail)
        audit(db, settlement, "reversal_linked" if Decimal(payload.amount) else "reversal_released",
              amount=payload.amount, transaction_id=str(payload.transaction_id))
    settlement.version += 1
    db.flush()


def settlement_status(earning_status, expected, received, reversed_amount, overdue, adjusted, disputed):
    if earning_status == "voided" or (received > ZERO and received == reversed_amount):
        return "reversed"
    remaining = expected - received + reversed_amount
    if remaining == ZERO:
        return "adjusted" if adjusted or reversed_amount else "matched"
    if disputed:
        return "disputed"
    if remaining < ZERO:
        return "overpaid"
    if overdue:
        return "overdue"
    return "partially_received" if received > reversed_amount else "pending"


def view(db, worker, settlement, pairs, *, include_history=False):
    from app.services.trust_bundle import settlement_draft_open

    earning = inbox.owned(db, worker, Tx, settlement.earning_id)
    source = inbox.owned(db, worker, IncomeSource, settlement.source_id)
    receipts = []
    for (earning_id, receipt_id), amount in pairs.items():
        if earning_id == earning.id:
            tx = inbox.owned(db, worker, Tx, receipt_id)
            if tx.status == "posted" and tx.received_at:
                receipts.append(wire.PaymentOut(transaction_id=receipt_id, amount=money(amount), posted_at=tx.received_at))
    reversals = [wire.PaymentOut(transaction_id=tx.id, amount=money(link.amount), posted_at=tx.occurred_at)
                 for link, tx in reversal_rows(db, settlement) if tx.status == "posted"]
    receipts.sort(key=lambda item: (item.posted_at, item.transaction_id))
    received = sum((Decimal(item.amount) for item in receipts), ZERO)
    reversed_amount = sum((Decimal(item.amount) for item in reversals), ZERO)
    as_of = today()
    days = max(0, (as_of - settlement.due_date).days)
    disputed = settlement_draft_open(db, worker.id, settlement.grievance_id)
    status = settlement_status(earning.status, settlement.expected, received, reversed_amount, days,
                               settlement.adjusted, disputed)
    history = []
    if include_history:
        events = db.scalars(select(AuditEvent).where(
            AuditEvent.worker_id == worker.id, AuditEvent.resource_type == "platform_settlement",
            AuditEvent.resource_id == str(settlement.id),
        ).order_by(AuditEvent.created_at, AuditEvent.id))
        history = [wire.DecisionOut(action=event.event_type, at=event.created_at, reason=event.event_metadata.get("reason"),
                     amount=event.event_metadata.get("amount"), due_date=event.event_metadata.get("due_date"))
                   for event in events]
    original = db.get(Candidate, settlement.expected_candidate_id) if settlement.expected_candidate_id else None
    revised = db.get(Candidate, settlement.adjustment_candidate_id) if settlement.adjustment_candidate_id else None
    return wire.SettlementOut(id=settlement.id, earning_id=earning.id, source_name=source.source_name,
        expected_candidate_id=original.id if statement(original) else None,
        adjustment_candidate_id=revised.id if statement(revised) else None,
        original_due_date=settlement.original_due_date, due_date=settlement.due_date,
        original_expected=money(settlement.original_expected), expected=money(settlement.expected),
        received=money(received), reversed_amount=money(reversed_amount), net_received=money(received - reversed_amount),
        difference=money(settlement.expected - received + reversed_amount), status=status,
        as_of_date=as_of, days_past_due=days, receipts=receipts, reversals=reversals,
        components=compare_components(original, revised), history=history, version=settlement.version,
        grievance_id=settlement.grievance_id)
