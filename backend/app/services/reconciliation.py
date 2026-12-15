"""Worker-serialized reconciliation. All writes share the ledger transaction."""
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select, update

from app.models.ledger import (
    CanonicalTransaction as Tx, DataConnection, LedgerProjection, ReconciliationChange as Change,
    TransactionCandidate as Candidate,
)
from app.models.ledger_backfill_v1 import utc, ZERO
from app.models.tables import Earning, Expense, Worker, utcnow
from app.schemas import reconciliation as wire
from app.schemas.ledger import CandidateReview
from app.services import inbox, ledger, matching
from app.services.financial_extraction import POSTING


def serialize(db, worker_id):
    # A no-op UPDATE holds a per-worker row lock on PostgreSQL and a writer lock
    # on SQLite. Do this before querying matches, including the empty-block case.
    if db.execute(update(Worker).where(Worker.id == worker_id).values(
        updated_at=Worker.updated_at,
    ).execution_options(synchronize_session=False)).rowcount != 1:
        raise HTTPException(404)


def revision(db, worker_id):
    return db.scalar(select(func.max(Change.revision)).where(Change.worker_id == worker_id)) or 0


def append(db, worker_id, action, tx_id, reasons, *, candidate=None, previous=None, amount=None):
    change = Change(
        worker_id=worker_id, revision=revision(db, worker_id) + 1, action=action,
        candidate_id=candidate, transaction_id=tx_id, previous_id=previous, amount=amount,
        explanation=reasons, created_at=utcnow(),
    )
    db.add(change)
    db.flush()
    return change


def members(db, worker_id, tx_id):
    return db.scalars(select(Candidate).where(Candidate.worker_id == worker_id,
                                              Candidate.transaction_id == tx_id).order_by(Candidate.id)).all()


def require_member(db, worker, row, gmail):
    connection_id = row.evidence.connection_id
    connection = inbox.owned(db, worker, DataConnection, connection_id)
    if (connection.provider == "gmail") != gmail:
        raise HTTPException(403)
    if not row.evidence.available:
        raise HTTPException(409, "Evidence expired")
    inbox.require_active(db, worker, connection_id, row.source_id, provider=connection.provider)


def active_tx(db, worker, tx_id, gmail):
    tx = inbox.owned(db, worker, Tx, tx_id)
    if tx.status != "posted" or tx.currency != "INR":
        raise HTTPException(409)
    for row in members(db, worker.id, tx.id):
        require_member(db, worker, row, gmail)
    return tx


def select_target(db, worker, options, target, gmail):
    option = next((m for m in options if m.transaction_id == target and m.linkable), None)
    if not option:
        raise HTTPException(409, "Incompatible evidence")
    active_tx(db, worker, target, gmail)
    if not members(db, worker.id, target):
        option.reasons.append("independent_projection")
    return option


def confirm(db, worker, row, gmail, resolution=None):
    options = matching.matches(db, row)
    if resolution is not None:
        if not options:
            raise HTTPException(409, "Review changed")
        action = resolution.action
        target = resolution.transaction_id
    elif len(options) == 1 and options[0].method == "exact":
        action, target = "exact", options[0].transaction_id
    elif options:
        raise HTTPException(409, "Review possible matches")
    else:
        action, target = "confirm", None
    if target:
        option = select_target(db, worker, options, target, gmail)
        reasons = option.reasons + [f"points_{option.points}"]
    else:
        target = inbox.post_candidate(db, worker, row, separate=action == "separate")
        reasons = ["worker_kept_separate" if options else "no_matching_post"]
    append(db, worker.id, action, target, reasons, candidate=row.id)
    return target


def allocations(db, worker_id):
    """Latest absolute value wins per earning/receipt pair. Preserve prior choices."""
    pairs = {}
    for earning, receipt, amount in db.execute(select(
        Change.previous_id, Change.transaction_id, Change.amount,
    ).where(Change.worker_id == worker_id, Change.action == "allocate").order_by(Change.revision)):
        pairs[earning, receipt] = amount
    return {key: value for key, value in pairs.items() if value}


def require_unallocated(db, worker_id, tx_id):
    from app.services.settlements import reversal_in_use

    if any(tx_id in pair for pair in allocations(db, worker_id)) or reversal_in_use(db, worker_id, tx_id):
        raise HTTPException(409, "Release allocations before changing a transaction")


def capacity(tx):
    if tx.direction != "credit" or tx.currency != "INR":
        return None
    if tx.economic_type == "earning":
        return max(ZERO, tx.amount - tx.deduction_amount)
    if tx.economic_type == "payout_receipt" and tx.category != "Other income" and tx.received_at:
        return tx.amount
    return None


def allocate(db, worker, payload, gmail):
    from app.services.settlements import expected_capacity, require_receipts_cover_reversals

    # Removing an existing allocation needs no new access to source evidence.
    amount = Decimal(payload.amount)
    if amount:
        earning = active_tx(db, worker, payload.earning_id, gmail)
        receipt = active_tx(db, worker, payload.receipt_id, gmail)
    else:
        earning = inbox.owned(db, worker, Tx, payload.earning_id)
        receipt = inbox.owned(db, worker, Tx, payload.receipt_id)
    if earning.economic_type != "earning" or receipt.economic_type != "payout_receipt":
        raise HTTPException(409)
    pairs = allocations(db, worker.id)
    previous = pairs.pop((earning.id, receipt.id), ZERO)
    for tx in (earning, receipt):
        limit = capacity(tx)
        used = sum((value for pair, value in pairs.items() if tx.id in pair), ZERO)
        if limit is None or (amount > previous and used + amount > expected_capacity(db, tx, limit)):
            raise HTTPException(409, "Allocation exceeds available amount")
        if tx.id == earning.id:
            require_receipts_cover_reversals(db, worker.id, tx.id, used + amount)
    if previous == amount:
        raise HTTPException(409, "Unchanged allocation")
    return append(db, worker.id, "allocate", receipt.id, ["worker_allocated", f"prior_{previous:.2f}"],
                  previous=earning.id, amount=amount)


def retire(db, tx):
    require_unallocated(db, tx.worker_id, tx.id)
    if tx.economic_type in ("earning", "expense"):
        link = db.get(LedgerProjection, tx.id)
        if not link:
            raise HTTPException(409)
        record = db.get(Earning, link.earning_id) if link.earning_id else db.get(Expense, link.expense_id)
        ledger.void_record(db, record)
    else:
        tx.status = "voided"
        tx.voided_at = utcnow()
        inbox.audit(db, tx, "transaction_voided")
    db.flush()


def independent_post(db, tx):
    # A direct CSV/legacy projection existed before its first attached observation.
    first = db.scalar(select(Change.explanation).where(Change.worker_id == tx.worker_id,
        Change.transaction_id == tx.id, Change.action != "allocate").order_by(Change.revision).limit(1))
    return tx.review_state == "legacy" or "independent_projection" in (first or [])


def correct(db, worker, row, old, payload):
    if old.economic_type == "earning":
        raise HTTPException(409, "Earnings cannot be converted into bank receipts")
    label = payload.classification
    if label == "original":
        first = db.scalar(select(Change.previous_id).where(
            Change.worker_id == worker.id, Change.candidate_id == row.id, Change.action == "correct",
        ).order_by(Change.revision).limit(1))
        if not first:
            raise HTTPException(409)
        initial = inbox.owned(db, worker, Tx, first)
        kind, expense, category = initial.economic_type, initial.expense_type, initial.category
    else:
        kind, direction, expense, category = POSTING[label]
        if direction and direction != row.direction:
            raise HTTPException(409)
    if (kind, expense, category) == (old.economic_type, old.expense_type, old.category):
        raise HTTPException(409)
    retire(db, old)
    # The composite FK includes kind. Stage from a detached copy until the replacement exists.
    proposal = Candidate(id=row.id, worker_id=row.worker_id, currency=row.currency,
                         occurred_at=row.occurred_at, direction=row.direction, amount=row.amount,
                         reference=row.reference, masked_account=row.masked_account, platform=row.platform,
                         economic_type=kind, expense_type=expense, category=category, evidence=row.evidence)
    # An explicit restore reinstates the worker's original independent posting.
    # A new classification still needs conflict resolution before it may post.
    if label != "original" and matching.matches(db, proposal):
        raise HTTPException(409, "Another posting may represent the corrected event")
    target = inbox.post_candidate(db, worker, proposal, replacement=True)
    row.economic_type, row.expense_type, row.category = kind, expense, category
    return target


def move(db, worker, payload, gmail):
    row = inbox.owned(db, worker, Candidate, payload.candidate_id)
    if row.review_state != "confirmed":
        raise HTTPException(409)
    old = active_tx(db, worker, row.transaction_id, gmail)
    shared = len(members(db, worker.id, old.id)) > 1 or independent_post(db, old)
    action = payload.action
    if (action in ("split", "relink")) != shared:
        raise HTTPException(409, "Split a shared observation before changing its purpose")
    require_unallocated(db, worker.id, old.id)
    if action == "split":
        target = inbox.post_candidate(db, worker, row, replacement=True, separate=True)
        reasons = ["worker_split"]
    elif action == "correct":
        target = correct(db, worker, row, old, payload)
        reasons = ["worker_corrected", payload.classification]
    else:
        target = payload.transaction_id
        option = select_target(db, worker, matching.matches(db, row), target, gmail)
        reasons = option.reasons + [f"points_{option.points}"]
        if action == "merge":
            retire(db, old)
    row.transaction_id = target
    inbox.audit(db, row, f"reconciliation_{action}")
    return append(db, worker.id, action, target, reasons, previous=old.id, candidate=row.id)


def change_view(change):
    return wire.Change(
        revision=change.revision, action=change.action, candidate_id=change.candidate_id,
        previous_id=change.previous_id, transaction_id=change.transaction_id,
        amount=f"{change.amount:.2f}" if change.amount is not None else None,
        explanation=change.explanation, created_at=utc(change.created_at),
    )


def resolve(db, worker, payload, key, gmail):
    serialize(db, worker.id)
    operation = ledger.claim_operation(db, worker.id, key, payload)
    if operation.result:
        return wire.Change.model_validate(operation.result)
    if revision(db, worker.id) != payload.revision:
        raise HTTPException(409, "Refresh the review queue")
    if isinstance(payload, wire.ResolvePending):
        row = inbox.owned(db, worker, Candidate, payload.candidate_id)
        if row.review_state != "pending":
            raise HTTPException(409)
        inbox.review(db, worker, row.id, CandidateReview(
            decision="confirm", version=1, correction=payload.correction, allow_evaluation=payload.allow_evaluation,
        ), gmail=gmail, resolution=payload)
        change = db.get(Change, (worker.id, payload.revision + 1))
    elif isinstance(payload, wire.Allocate):
        change = allocate(db, worker, payload, gmail)
    else:
        change = move(db, worker, payload, gmail)
    result = change_view(change)
    operation.result = result.model_dump(mode="json")
    return result


def review_view(db, row, correction=None):
    facts = matching.facts(row, correction)
    return wire.Review(candidate_id=row.id, amount=f"{row.amount:.2f}", occurred_at=utc(row.occurred_at),
                       reference_suffix=facts.ref[-6:] if facts.ref else None,
                       counterparty=facts.merchant or None,
                       economic_type=facts.kind, direction=row.direction, origin=row.evidence.parser_version,
                       matches=matching.matches(db, row, correction))


def correction_choices(db, tx, row):
    if tx.economic_type == "earning":
        return []
    choices = [key for key, (kind, direction, expense, category) in POSTING.items()
               if direction in (None, tx.direction) and (kind, expense, category) != (
                   tx.economic_type, tx.expense_type, tx.category)]
    if db.scalar(select(Change.revision).where(Change.worker_id == tx.worker_id,
            Change.candidate_id == row.id, Change.action == "correct").limit(1)):
        choices.append("original")
    return choices


def workspace(db, worker, offset, limit, candidate_id=None, correction=None):
    from app.services.settlements import expected_capacity

    # Read the revision first. A concurrent commit makes this view stale, never authoritative.
    current = revision(db, worker.id)
    pending = select(Candidate).where(Candidate.worker_id == worker.id, Candidate.review_state == "pending")
    if candidate_id:
        pending = pending.where(Candidate.id == candidate_id)
    rows = db.scalars(pending.order_by(Candidate.id).offset(offset).limit(limit + 1)).all()
    conflicts = []
    for row in rows[:limit]:
        if not row.evidence.available:
            continue
        if correction and correction not in (row.extraction or {}).get("corrections", []):
            continue
        if row.validation_errors and not correction:
            continue
        view = review_view(db, row, correction)
        if view.matches:
            conflicts.append(view)
    if candidate_id:
        return wire.Workspace(revision=current, conflicts=conflicts, groups=[], allocations=[], history=[], more=False)
    transactions = db.scalars(select(Tx).where(
        Tx.worker_id == worker.id, Tx.status == "posted", Tx.currency == "INR",
    ).order_by(Tx.created_at.desc(), Tx.id).offset(offset).limit(limit + 1)).all()
    pairs = allocations(db, worker.id)
    groups = []
    for tx in transactions[:limit]:
        attached = members(db, worker.id, tx.id)
        views = [review_view(db, row) for row in attached if row.evidence.available]
        if not views and not capacity(tx):
            continue
        shared = bool(views) and (len(attached) > 1 or independent_post(db, tx))
        choices = correction_choices(db, tx, attached[0]) if views and not shared else []
        used = sum((v for pair, v in pairs.items() if tx.id in pair), ZERO)
        limit_amount = capacity(tx)
        if limit_amount is not None and tx.economic_type == "earning":
            limit_amount = expected_capacity(db, tx, limit_amount)
        groups.append(wire.Group(
            transaction_id=tx.id, economic_type=tx.economic_type, category=tx.category,
            amount=f"{tx.amount:.2f}", currency=tx.currency, direction=tx.direction,
            occurred_at=utc(tx.occurred_at), observations=views, corrections=choices, can_split=shared,
            capacity=f"{limit_amount:.2f}" if limit_amount is not None else None, allocated=f"{used:.2f}",
        ))
    history = db.scalars(select(Change).where(Change.worker_id == worker.id).order_by(
        Change.revision.desc()).offset(offset).limit(limit + 1)).all()
    return wire.Workspace(
        revision=current, conflicts=conflicts, groups=groups,
        allocations=[wire.Allocation(earning_id=e, receipt_id=r, amount=f"{value:.2f}")
                     for (e, r), value in pairs.items()],
        history=[change_view(item) for item in history[:limit]],
        more=max(len(rows), len(transactions), len(history)) > limit,
    )
