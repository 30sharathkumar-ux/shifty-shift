"""Explicit attribution of existing ledger rows and observational comparison."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal
from statistics import median
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, delete, func, or_, select

from app.models.ledger import (
    CanonicalTransaction as Tx, PlatformSettlement, SettlementReversal, WorkSession as Session, WorkSessionEntry as Link,
)
from app.models.ledger_backfill_v1 import KOLKATA, ZERO, utc
from app.models.tables import IncomeSource, utcnow
from app.schemas import profitability as wire
from app.services import inbox, reconciliation
from app.services.audit import record_audit_event
from app.services.financial_engine import quantize_money

THREE_DP = Decimal("0.001")


def period(start, end):
    if not 0 <= (end - start).days <= 365:
        raise HTTPException(422, "Enter an ordered period of up to 366 calendar days")


def owned_session(db, worker, id):
    return inbox.owned(db, worker, Session, id)


def eligible(worker, start, end):
    return (
        Tx.worker_id == worker.id, Tx.status == "posted", Tx.currency == "INR",
        Tx.effective_date.between(start, end), Tx.provenance.not_in(("estimated", "hypothetical")),
        or_(Tx.economic_type == "earning", and_(Tx.economic_type == "expense", Tx.expense_type == "work_related")),
    )


def entry(row):
    return wire.Entry(id=row.id, economic_type=row.economic_type, amount=row.amount,
                      category=row.category, status=row.status)


def assignments(db, worker, session_id):
    return db.scalars(select(Tx).join(Link, and_(Tx.worker_id == Link.worker_id, Tx.id == Link.transaction_id))
        .where(Link.worker_id == worker.id, Link.session_id == session_id)
        .order_by(Tx.economic_type, Tx.occurred_at, Tx.id)).all()


def session_view(db, worker, row):
    return wire.SessionOut(
        id=row.id, source_id=row.source_id, work_date=row.work_date, started_at=row.started_at,
        ended_at=row.ended_at,
        distance_km=row.distance_km.quantize(THREE_DP) if row.distance_km is not None else None,
        costs_reviewed=row.costs_reviewed,
        incentive_context=row.incentive_context, entries=[entry(tx) for tx in assignments(db, worker, row.id)],
        version=row.version, voided_at=row.voided_at,
    )


def options(db, worker, source_id, day, session_id, limit, offset):
    inbox.owned(db, worker, IncomeSource, source_id)
    assigned = select(Link.transaction_id).where(Link.worker_id == worker.id)
    if session_id:
        owned_session(db, worker, session_id)
        assigned = assigned.where(Link.session_id != session_id)
    query = select(Tx).where(*eligible(worker, day, day),
                             or_(Tx.economic_type == "expense", Tx.source_id == source_id),
                             Tx.id.not_in(assigned))
    return [entry(tx) for tx in db.scalars(query.order_by(Tx.occurred_at.desc(), Tx.id).offset(offset).limit(limit))]


def audit(db, row, action, ids=()):
    record_audit_event(db, worker_id=row.worker_id, actor_type="worker", event_type=action,
                       resource_type="work_session", resource_id=str(row.id),
                       event_metadata={"version": row.version, "ledger_ids": [str(id) for id in ids]})


def check_version(row, version):
    if row.voided_at or row.version != version:
        raise HTTPException(409, "Refresh the session before editing it")


def replace(db, worker, payload, row=None):
    inbox.owned(db, worker, IncomeSource, payload.source_id)
    now = utcnow()
    first = utc(payload.started_at) if payload.started_at else None
    last = utc(payload.ended_at) if payload.ended_at else None
    if payload.work_date > now.astimezone(KOLKATA).date() or (last and last > now):
        raise HTTPException(422, "Confirm a completed work session")
    if row:
        check_version(row, payload.version)
    if first and last:
        overlaps = select(Session.id).where(
            Session.worker_id == worker.id, Session.voided_at.is_(None),
            Session.started_at < last, Session.ended_at > first,
        )
        if row:
            overlaps = overlaps.where(Session.id != row.id)
        if db.scalar(overlaps.limit(1)):
            raise HTTPException(409, "Confirmed session times overlap")
    ids = payload.earning_ids + payload.expense_ids
    valid = db.scalars(select(Tx).where(*eligible(worker, payload.work_date, payload.work_date), or_(
        and_(Tx.economic_type == "earning", Tx.source_id == payload.source_id, Tx.id.in_(payload.earning_ids)),
        and_(Tx.economic_type == "expense", Tx.id.in_(payload.expense_ids)),
    ))).all() if ids else []
    if len(valid) != len(ids):
        raise HTTPException(409, "Select posted earnings and work expenses on this work date")
    claimed = select(Link.session_id).where(Link.worker_id == worker.id, Link.transaction_id.in_(ids))
    if row:
        claimed = claimed.where(Link.session_id != row.id)
    if ids and db.scalar(claimed.limit(1)):
        raise HTTPException(409, "A ledger item is already assigned to another session")

    values = dict(source_id=payload.source_id, work_date=payload.work_date, started_at=first, ended_at=last,
                  distance_km=Decimal(payload.distance_km) if payload.distance_km is not None else None,
                  costs_reviewed=payload.costs_reviewed, incentive_context=payload.incentive_context)
    if row is None:
        row = Session(id=uuid4(), worker_id=worker.id, created_at=now, version=1, **values)
        db.add(row)
        action = "session_confirmed"
    else:
        db.execute(delete(Link).where(Link.worker_id == worker.id, Link.session_id == row.id))
        for key, value in values.items():
            setattr(row, key, value)
        row.version += 1
        action = "session_corrected"
    db.flush()
    db.add_all(Link(worker_id=worker.id, session_id=row.id, transaction_id=id) for id in ids)
    audit(db, row, action, ids)
    db.flush()
    return row


def void(db, worker, row, payload):
    check_version(row, payload.version)
    prior = assignments(db, worker, row.id)
    db.execute(delete(Link).where(Link.worker_id == worker.id, Link.session_id == row.id))
    row.voided_at = utcnow()
    row.version += 1
    audit(db, row, "session_voided", [tx.id for tx in prior])
    db.flush()


def payout_delays(db, worker, earnings):
    """Signed calendar days from the due date to fully allocated payment."""
    if not earnings:
        return {}
    tracked = {row.earning_id: row for row in db.scalars(select(PlatformSettlement).where(
        PlatformSettlement.worker_id == worker.id,
    )) if row.earning_id in earnings}
    reversed_settlements = set(db.scalars(select(SettlementReversal.settlement_id).where(
        SettlementReversal.worker_id == worker.id,
    )))
    allocated = defaultdict(dict)
    for (earning_id, receipt_id), amount in reconciliation.allocations(db, worker.id).items():
        if earning_id in earnings:
            allocated[receipt_id][earning_id] = amount
    ids = list(allocated)
    installments = defaultdict(list)
    for start in range(0, len(ids), 300):
        for tx in db.scalars(select(Tx).where(
            Tx.worker_id == worker.id, Tx.id.in_(ids[start:start + 300]), Tx.status == "posted",
            Tx.economic_type == "payout_receipt", Tx.received_at.is_not(None),
        )):
            for earning_id, amount in allocated[tx.id].items():
                installments[earning_id].append((utc(tx.received_at), amount))
    result = {}
    for id, payments in installments.items():
        earning = earnings[id]
        settlement = tracked.get(id)
        if settlement:
            if settlement.id in reversed_settlements:
                continue
            due, expected = settlement.due_date, settlement.expected
        elif earning.payout_at:
            due = utc(earning.payout_at).astimezone(KOLKATA).date()
            expected = earning.amount - earning.deduction_amount
        else:
            continue
        if expected <= ZERO:
            continue
        received = ZERO
        for at, amount in sorted(payments):
            received += amount
            if received >= expected:
                result[id] = (at.astimezone(KOLKATA).date() - due).days
                break
    return result


@dataclass(frozen=True)
class Observation:
    session: Session
    earnings: list[Tx]
    costs: list[Tx]
    withdrawn: bool

    @property
    def hours(self):
        if self.session.started_at and self.session.ended_at:
            delta = utc(self.session.ended_at) - utc(self.session.started_at)
            elapsed = Decimal(delta.days * 86400 + delta.seconds) + Decimal(delta.microseconds).scaleb(-6)
            return elapsed / Decimal(3600) if elapsed > ZERO else None
        return None

    @property
    def net(self):
        return sum((tx.amount - tx.deduction_amount for tx in self.earnings), ZERO) - sum(
            (tx.amount for tx in self.costs), ZERO,
        )

    @property
    def usable(self):
        return bool(self.earnings) and self.session.costs_reviewed and not self.withdrawn

    def pairing_window(self):
        if not self.usable or not self.hours or self.session.incentive_context == "unknown":
            return None
        start = utc(self.session.started_at).astimezone(KOLKATA)
        end = (utc(self.session.ended_at) - timedelta(microseconds=1)).astimezone(KOLKATA)
        if start.date() != end.date() or start.hour // 6 != end.hour // 6:
            return None
        bands = ("00:00–06:00", "06:00–12:00", "12:00–18:00", "18:00–24:00")
        return (start.date(), bands[start.hour // 6], self.session.incentive_context,
                any(tx.incentive_amount > ZERO for tx in self.earnings))


def metrics(sample, delays, *, rates_allowed=True):
    earnings = [tx for item in sample for tx in item.earnings]
    costs = [tx for item in sample for tx in item.costs]
    hours = [value for item in sample if (value := item.hours) is not None]
    distances = [item.session.distance_km for item in sample if item.session.distance_km is not None]
    delays = [delays[tx.id] for tx in earnings if tx.id in delays]
    time_total, km_total = sum(hours, ZERO), sum(distances, ZERO)
    net = sum((item.net for item in sample), ZERO)
    covered = bool(sample) and all(item.usable for item in sample)
    hourly = (rates_allowed and covered and len(hours) == len(sample) and time_total > ZERO)
    distance = (rates_allowed and covered and len(distances) == len(sample) and km_total > ZERO)
    extremes = [item.net / item.hours for item in sample] if hourly else []
    return wire.Observations(
        gross_earned=quantize_money(sum((tx.amount for tx in earnings), ZERO)) if earnings else None,
        incentives=quantize_money(sum((tx.incentive_amount for tx in earnings), ZERO)) if earnings else None,
        platform_deductions=quantize_money(sum((tx.deduction_amount for tx in earnings), ZERO)) if earnings else None,
        assigned_operating_costs=quantize_money(sum((tx.amount for tx in costs), ZERO)) if costs or covered else None,
        net_after_assigned_costs=quantize_money(net) if earnings else None,
        sessions=len(sample), dates=len({item.session.work_date for item in sample}),
        sessions_with_earnings=sum(bool(item.earnings) for item in sample),
        sessions_with_hours=len(hours), sessions_with_distance=len(distances),
        sessions_with_reviewed_costs=sum(item.session.costs_reviewed and not item.withdrawn for item in sample),
        recorded_hours=quantize_money(time_total) if hours else None,
        recorded_distance_km=km_total if distances else None,
        net_per_hour=quantize_money(net / time_total) if hourly else None,
        net_per_km=quantize_money(net / km_total) if distance else None,
        minimum_session_net_per_hour=quantize_money(min(extremes)) if extremes else None,
        maximum_session_net_per_hour=quantize_money(max(extremes)) if extremes else None,
        incentive_contexts=sorted({item.session.incentive_context for item in sample}),
        payout_delay_samples=len(delays),
        median_days_after_due=median([Decimal(value) for value in delays]) if delays else None,
    )


def report(db, worker, start, end, pair=None):
    period(start, end)
    sources = {row.id: row.source_name for row in db.scalars(select(IncomeSource).where(
        IncomeSource.worker_id == worker.id,
    ).order_by(func.lower(IncomeSource.source_name), IncomeSource.id))}
    if pair and not all(id in sources for id in pair):
        raise HTTPException(404, "Source unavailable")

    scope = (Session.worker_id == worker.id, Session.work_date.between(start, end), Session.voided_at.is_(None))
    rows = db.scalars(select(Session).where(*scope)).all()
    by_session = defaultdict(list)
    for session_id, tx in db.execute(select(Link.session_id, Tx).join(
        Session, and_(Link.worker_id == Session.worker_id, Link.session_id == Session.id),
    ).join(Tx, and_(Link.worker_id == Tx.worker_id, Link.transaction_id == Tx.id)).where(*scope)):
        by_session[session_id].append(tx)
    by_source = defaultdict(list)
    earnings = {}
    for row in rows:
        entries = by_session[row.id]
        posted = [tx for tx in entries if tx.status == "posted"]
        earned = [tx for tx in posted if tx.economic_type == "earning"]
        earnings.update({tx.id: tx for tx in earned})
        by_source[row.source_id].append(Observation(
            row, earned, [tx for tx in posted if tx.economic_type == "expense"], len(entries) != len(posted),
        ))

    unattributed = defaultdict(list)
    costs, cost_count = ZERO, 0
    already_assigned = select(Link.transaction_id).where(Link.worker_id == worker.id)
    for tx in db.scalars(select(Tx).where(*eligible(worker, start, end), Tx.id.not_in(already_assigned))):
        if tx.economic_type == "expense":
            costs += tx.amount
            cost_count += 1
        else:
            unattributed[tx.source_id].append(tx.amount)
    delays = payout_delays(db, worker, earnings)

    def platform(id, sample, *, rates_allowed=True, show_unassigned=True):
        missing = unattributed[id] if show_unassigned else []
        return wire.PlatformResult(source_id=id, source_name=sources[id],
            unassigned_gross=quantize_money(sum(missing, ZERO)), unassigned_earnings=len(missing),
            activity=metrics(sample, delays, rates_allowed=rates_allowed))

    comparison = None
    if pair:
        groups = []
        for source_id in pair:
            windows = defaultdict(list)
            for item in by_source[source_id]:
                window = item.pairing_window()
                if window is not None:
                    windows[window].append(item)
            groups.append(windows)
        shared = sorted(groups[0].keys() & groups[1].keys())
        matched_dates = len({key[0] for key in shared})
        enough = matched_dates >= 2
        comparison = wire.Comparison(
            sample="matched_observations" if enough else "insufficient", matched_dates=matched_dates,
            windows=[wire.Window(work_date=day, time_band=band, incentive_context=context,
                                 recorded_incentives=incentives) for day, band, context, incentives in shared],
            platforms=[platform(id, [item for key in shared for item in group[key]],
                                rates_allowed=enough, show_unassigned=False)
                       for id, group in zip(pair, groups, strict=True)],
        )
    return wire.Report(start_date=start, end_date=end, unallocated_operating_costs=quantize_money(costs),
                       unallocated_cost_records=cost_count,
                       platforms=[platform(id, by_source[id]) for id in sources], comparison=comparison)
