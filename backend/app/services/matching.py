"""Deterministic blocking and explainable match ranking. Points are not probabilities."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
import re
from uuid import UUID

from sqlalchemy import and_, func, or_, select

from app.models.ledger import CanonicalTransaction as Tx, LedgerProjection, TransactionCandidate as Candidate
from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.models.tables import Earning, utcnow
from app.schemas.reconciliation import Match


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", (value or "").casefold()))


def reference(value):
    # Never treat private operation keys as provider references, or remove leading zeroes.
    if not value or re.fullmatch(r"(?:csv_[a-f0-9]{24}|(?:msg|doc):[a-f0-9]{64})", value):
        return None
    return value.upper()


@dataclass(frozen=True)
class Facts:
    kind: str
    direction: str
    currency: str
    amount: Decimal
    occurred: datetime
    ref: str | None = None
    account: str | None = None
    mask: str | None = None
    connection: UUID | None = None
    merchant: str = ""
    source: UUID | None = None
    purpose: str | None = None
    origin: str = "structured-v1"
    components: tuple = ()


def facts(row, correction=None):
    from app.services.financial_extraction import POSTING

    kind, expense, category = row.economic_type, row.expense_type, row.category
    if correction:
        kind, _, expense, category = POSTING[correction]
    bank = row.bank or {}
    extracted = row.extraction or {}
    parts = row.breakdown or {}
    purpose = expense if kind == "expense" else None
    if kind == "payout_receipt":
        purpose = "other_income" if category == "Other income" else "payout"
    if kind == "transfer":
        purpose = "savings" if category == "Savings transfer" else "transfer"
    components = tuple(Decimal(parts.get(key, "0")) for key in (
        "incentive_amount", "tip_amount", "deduction_amount",
    )) if kind == "earning" else ()
    return Facts(
        kind, row.direction, row.currency, row.amount, utc(row.occurred_at), reference(row.reference),
        bank.get("account_key"), row.masked_account, row.evidence.connection_id,
        normalized(extracted.get("counterparty") or extracted.get("platform") or row.platform),
        row.source_id, purpose, row.evidence.parser_version, components,
    )


@dataclass(frozen=True)
class Score:
    method: str
    points: int
    reasons: list[str]
    linkable: bool


def score(a: Facts, b: Facts) -> Score | None:
    if (a.currency, a.direction, a.kind, a.source) != (b.currency, b.direction, b.kind, b.source):
        return None
    same_ref = bool(a.ref and a.ref == b.ref)
    if a.ref and b.ref and not same_ref:
        return None
    if (a.account and b.account and a.account != b.account) or (a.mask and b.mask and a.mask != b.mask):
        return None
    same_day = a.occurred.astimezone(KOLKATA).date() == b.occurred.astimezone(KOLKATA).date()
    close = abs(a.occurred - b.occurred) <= timedelta(hours=48)
    merchant = bool(a.merchant and a.merchant == b.merchant)
    if not same_ref and (a.amount != b.amount or not (same_day or (close and merchant))):
        return None
    reasons = ["same_direction", "same_event_type"]
    points = 0
    if same_ref:
        reasons.append("same_reference")
        points += 6
    scoped = bool((a.account and a.account == b.account) or (
        a.mask and a.mask == b.mask and a.connection and a.connection == b.connection
    ))
    if scoped:
        points += 3
        reasons.append("same_account_scope")
    if a.amount == b.amount:
        points += 2
        reasons.append("same_amount")
    if same_day:
        points += 2
        reasons.append("same_local_day")
    if merchant:
        points += 2
        reasons.append("same_counterparty")
    if a.origin != b.origin:
        points += 1
        reasons.append("different_parsers")
    problems = []
    if a.amount != b.amount:
        problems.append("amount_conflict")
    if not close:
        problems.append("date_conflict")
    if a.components != b.components:
        problems.append("component_conflict")
    if a.purpose != b.purpose:
        problems.append("purpose_conflict")
    if a.merchant and b.merchant and not merchant:
        problems.append("counterparty_conflict")
    if problems:
        return Score("collision", points, reasons + problems, False)
    if a.kind == "earning" and not (a.ref and b.ref) and a.occurred == b.occurred:
        reasons.append("same_earning_fingerprint")
        points += 3
    # An earning reference has an existing source-specific uniqueness contract.
    # Linking earnings always needs review. A time or amount score never auto-links.
    trustworthy_shape = bool(a.ref and len(a.ref) >= 6 and len(set(a.ref)) > 1
                             and a.ref not in {"UNKNOWN", "MISSING", "NOTAVAILABLE"})
    if same_ref and scoped and a.occurred == b.occurred and trustworthy_shape and a.kind != "earning":
        return Score("exact", points, reasons, True)
    return Score("review", points, reasons + ["verify_identity"], True)


def blocked(db, worker_id, a):
    instant = a.occurred
    span = timedelta(hours=48)
    floor = datetime.min.replace(tzinfo=instant.tzinfo)
    ceiling = datetime.max.replace(tzinfo=instant.tzinfo)
    start = instant - span if instant >= floor + span else floor
    end = instant + span if instant <= ceiling - span else ceiling
    window = and_(Candidate.amount == a.amount, Candidate.occurred_at.between(start, end))
    block = or_(window, func.upper(Candidate.reference) == a.ref) if a.ref else window
    return db.scalars(select(Candidate).join(Tx, Tx.id == Candidate.transaction_id).where(
        Candidate.worker_id == worker_id, Candidate.review_state == "confirmed", Tx.status == "posted",
        Candidate.currency == a.currency, Candidate.direction == a.direction, Candidate.economic_type == a.kind,
        block,
    )).all()


def matches(db, row, correction=None):
    a = facts(row, correction)
    options = {}

    def consider(tx_id, b, expired=False):
        if tx_id == row.transaction_id:
            return
        result = score(a, b)
        if result is None:
            return
        if expired:
            result = Score("collision", 0, ["expired_observation"], False)
        option = Match(transaction_id=tx_id, method=result.method, points=result.points,
                       reasons=result.reasons, linkable=result.linkable, origin=b.origin,
                       reference_suffix=b.ref[-6:] if b.ref and not expired else None,
                       counterparty=(b.merchant or None) if not expired else None,
                       amount=f"{b.amount:.2f}", occurred_at=b.occurred)
        old = options.get(tx_id)
        if not old or (not option.linkable, option.method == "exact", option.points) > (
                not old.linkable, old.method == "exact", old.points):
            options[tx_id] = option

    for prior in blocked(db, row.worker_id, a):
        consider(prior.transaction_id, facts(prior), not prior.evidence.available)

    if a.kind == "earning":
        # Immediate CSV and legacy earnings may not yet have any inbox evidence.
        query = select(Tx, Earning).join(LedgerProjection, LedgerProjection.transaction_id == Tx.id).join(
            Earning, Earning.id == LedgerProjection.earning_id,
        ).where(Tx.worker_id == row.worker_id, Tx.source_id == a.source, Tx.status == "posted",
                Tx.currency == a.currency, or_(Tx.amount == a.amount,
                    func.upper(Earning.reference_id) == a.ref if a.ref else False))
        for tx, earning in db.execute(query):
            consider(tx.id, Facts("earning", "credit", tx.currency, tx.amount, utc(tx.occurred_at),
                                   reference(earning.reference_id), source=tx.source_id, origin="earning_projection",
                                   components=(tx.incentive_amount, tx.tip_amount, tx.deduction_amount)))
    # A weak observation already linked to a group cannot bridge incompatible
    # references or accounts. Check all members, including those outside the block.
    if options:
        group_rows = db.scalars(select(Candidate).where(
            Candidate.worker_id == row.worker_id, Candidate.transaction_id.in_(options.keys()),
        )).all()
        for member in group_rows:
            option = options[member.transaction_id]
            if option.linkable and score(a, facts(member)) is None:
                option.method, option.linkable = "collision", False
                option.reasons.append("incompatible_group")
    return sorted(options.values(), key=lambda m: (-m.points, str(m.transaction_id)))
