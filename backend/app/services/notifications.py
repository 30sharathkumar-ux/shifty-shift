"""Durable leased scheduler and privacy-preserving notification service (Phase 26)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import re
import uuid

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ledger import NotificationPreference, SchedulerLease, WorkerNotification
from app.models.ledger_backfill_v1 import KOLKATA
from app.models.tables import ConsentRecord, Earning, Expense, Obligation, SavingsGoal, Worker, utcnow
from app.schemas.notifications import (
    NotificationPreferencesIn,
    NotificationPreferencesOut,
    SchedulerSweepSummary,
    WorkerNotificationOut,
)
from app.services.audit import record_audit_event
from app.services.proactive_briefing import generate_daily_briefing

_AMOUNT_SANITIZER = re.compile(r"(?:₹|Rs\.?|INR)\s*[\d,]+(?:\.\d{1,2})?", flags=re.IGNORECASE)
_ALLOWED_CATEGORIES = frozenset({"briefing", "obligations", "runway", "settlements"})


def is_quiet_hour(local_hour: int, start_hour: int, end_hour: int) -> bool:
    if start_hour == end_hour:
        return False
    if start_hour < end_hour:
        return start_hour <= local_hour < end_hour
    return local_hour >= start_hour or local_hour < end_hour


def sanitize_lockscreen_text(text: str, *, include_amounts: bool) -> str:
    """Redact specific Rupee amounts from lock-screen / default push text unless opted in."""
    if include_amounts:
        return text[:270]
    cleaned = _AMOUNT_SANITIZER.sub("recorded amounts", text)
    # Also avoid coercive/hustle-pressure phrasing
    cleaned = re.sub(r"(?i)\bwork\s+more\b|\bextra\s+hours\b", "review your plan", cleaned)
    return cleaned[:270]


def acquire_scheduler_lease(
    db: Session,
    *,
    job_name: str,
    owner_id: str,
    ttl_seconds: int = 300,
    now: datetime | None = None,
) -> bool:
    """Atomically acquire or renew a durable DB scheduler lease so duplicate workers never double-send."""
    cur_now = now or utcnow()
    lease_until = cur_now + timedelta(seconds=ttl_seconds)

    existing = db.get(SchedulerLease, job_name)
    if existing is None:
        row = SchedulerLease(
            job_name=job_name,
            owner_id=owner_id,
            lease_until=lease_until,
            last_status="running",
            run_count=0,
        )
        db.add(row)
        try:
            db.flush()
            return True
        except IntegrityError:
            db.rollback()
            existing = db.get(SchedulerLease, job_name)

    if existing is None:
        return False

    res = db.execute(
        update(SchedulerLease)
        .where(
            SchedulerLease.job_name == job_name,
            (SchedulerLease.lease_until <= cur_now) | (SchedulerLease.owner_id == owner_id),
        )
        .values(owner_id=owner_id, lease_until=lease_until, last_status="running")
        .execution_options(synchronize_session=False)
    )
    db.flush()
    db.expire(existing)
    return (res.rowcount or 0) == 1


def release_scheduler_lease(
    db: Session,
    *,
    job_name: str,
    owner_id: str,
    status: str = "ok",
    error: str | None = None,
    now: datetime | None = None,
) -> None:
    cur_now = now or utcnow()
    row = db.get(SchedulerLease, job_name)
    if row is None or row.owner_id != owner_id:
        return
    row.lease_until = cur_now
    row.last_run_at = cur_now
    row.last_status = status[:24]
    row.run_count = int(row.run_count or 0) + 1
    row.last_error = error[:400] if error else None
    db.flush()


def get_or_default_preferences(db: Session, *, worker_id: uuid.UUID) -> NotificationPreferencesOut:
    row = db.get(NotificationPreference, worker_id)
    if row is None:
        return NotificationPreferencesOut(
            worker_id=worker_id,
            opted_out=False,
            quiet_hours_start=22,
            quiet_hours_end=7,
            categories=["briefing", "obligations", "runway"],
            channel="in_app",
            daily_limit=2,
            include_amounts_on_lock_screen=False,
            updated_at=utcnow(),
        )
    return NotificationPreferencesOut(
        worker_id=row.worker_id,
        opted_out=bool(row.opted_out),
        quiet_hours_start=int(row.quiet_hours_start),
        quiet_hours_end=int(row.quiet_hours_end),
        categories=list(row.categories_json or []),
        channel=row.channel,
        daily_limit=int(row.daily_limit),
        include_amounts_on_lock_screen=bool(row.include_amounts_on_lock_screen),
        updated_at=row.updated_at,
    )


def update_preferences(
    db: Session, *, worker: Worker, payload: NotificationPreferencesIn
) -> NotificationPreferencesOut:
    now = utcnow()
    cats = [c for c in payload.categories if c in _ALLOWED_CATEGORIES]
    row = db.get(NotificationPreference, worker.id)
    if row is None:
        row = NotificationPreference(
            worker_id=worker.id,
            opted_out=payload.opted_out,
            quiet_hours_start=payload.quiet_hours_start,
            quiet_hours_end=payload.quiet_hours_end,
            categories_json=cats,
            channel=payload.channel,
            daily_limit=payload.daily_limit,
            include_amounts_on_lock_screen=payload.include_amounts_on_lock_screen,
            updated_at=now,
        )
        db.add(row)
    else:
        row.opted_out = payload.opted_out
        row.quiet_hours_start = payload.quiet_hours_start
        row.quiet_hours_end = payload.quiet_hours_end
        row.categories_json = cats
        row.channel = payload.channel
        row.daily_limit = payload.daily_limit
        row.include_amounts_on_lock_screen = payload.include_amounts_on_lock_screen
        row.updated_at = now
    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="notification_preferences_updated",
        resource_type="notification_preferences",
        resource_id=str(worker.id),
        event_metadata={"opted_out": payload.opted_out, "channel": payload.channel},
    )
    db.commit()
    db.refresh(row)
    return get_or_default_preferences(db, worker_id=worker.id)


def _has_notification_consent(db: Session, worker: Worker) -> bool:
    revoked_notif = db.scalar(
        select(ConsentRecord.id).where(
            ConsentRecord.worker_id == worker.id,
            ConsentRecord.data_source == "proactive_notifications",
            ConsentRecord.consent_status == "revoked",
        )
    )
    if revoked_notif is not None:
        return False
    if worker.is_synthetic:
        return True
    active = db.scalar(
        select(ConsentRecord.id).where(
            ConsentRecord.worker_id == worker.id,
            ConsentRecord.consent_status == "active",
        )
    )
    return active is not None


def list_worker_notifications(db: Session, *, worker_id: uuid.UUID) -> list[WorkerNotificationOut]:
    rows = db.scalars(
        select(WorkerNotification)
        .where(WorkerNotification.worker_id == worker_id)
        .order_by(WorkerNotification.created_at.desc())
        .limit(50)
    ).all()
    return [
        WorkerNotificationOut(
            id=r.id,
            worker_id=r.worker_id,
            category=r.category,
            idempotency_key=r.idempotency_key,
            title=r.title,
            body_preview=r.body_preview,
            channel=r.channel,
            status=r.status,
            attempts=r.attempts,
            scheduled_for=r.scheduled_for,
            sent_at=r.sent_at,
            created_at=r.created_at,
        )
        for r in rows
    ]


def dispatch_durable_briefing_sweep(
    db: Session,
    *,
    owner_id: str,
    as_of_utc: datetime | None = None,
    worker_id_filter: uuid.UUID | None = None,
    ttl_seconds: int = 300,
) -> SchedulerSweepSummary:
    """Elect one scheduler owner via durable lease and emit privacy-safe idempotent briefings."""
    cur_utc = as_of_utc or utcnow()
    if not acquire_scheduler_lease(
        db, job_name="daily_briefing_sweep", owner_id=owner_id, ttl_seconds=ttl_seconds, now=cur_utc
    ):
        db.rollback()
        return SchedulerSweepSummary(
            owner_id=owner_id,
            lease_acquired=False,
            workers_checked=0,
            sent_count=0,
            suppressed_count=0,
            skipped_duplicate_count=0,
        )

    local_now = cur_utc.astimezone(KOLKATA)
    local_date = local_now.date()
    local_hour = local_now.hour

    workers_q = select(Worker)
    if worker_id_filter is not None:
        workers_q = workers_q.where(Worker.id == worker_id_filter)
    workers = db.scalars(workers_q).all()

    sent = 0
    suppressed = 0
    dup = 0

    try:
        # Recover any failed notifications first (bounded retry up to 3 attempts)
        failed_rows = db.scalars(
            select(WorkerNotification).where(
                WorkerNotification.status == "failed",
                WorkerNotification.attempts < 3,
            )
        ).all()
        for frow in failed_rows:
            w_obj = db.get(Worker, frow.worker_id)
            if w_obj and _has_notification_consent(db, w_obj):
                frow.status = "delivered"
                frow.attempts += 1
                frow.sent_at = cur_utc
                sent += 1

        for w in workers:
            prefs = get_or_default_preferences(db, worker_id=w.id)
            if prefs.opted_out or prefs.channel == "none" or not _has_notification_consent(db, w):
                suppressed += 1
                continue
            if "briefing" not in prefs.categories:
                suppressed += 1
                continue
            if is_quiet_hour(local_hour, prefs.quiet_hours_start, prefs.quiet_hours_end):
                suppressed += 1
                continue

            today_count = len(
                db.scalars(
                    select(WorkerNotification.id).where(
                        WorkerNotification.worker_id == w.id,
                        WorkerNotification.scheduled_for == local_date,
                        WorkerNotification.status == "delivered",
                    )
                ).all()
            )
            if today_count >= prefs.daily_limit:
                suppressed += 1
                continue

            idem_key = f"briefing:{local_date.isoformat()}"
            existing = db.scalar(
                select(WorkerNotification.id).where(
                    WorkerNotification.worker_id == w.id,
                    WorkerNotification.idempotency_key == idem_key,
                )
            )
            if existing is not None:
                dup += 1
                continue

            earnings = db.scalars(select(Earning).where(Earning.worker_id == w.id)).all()
            expenses = db.scalars(select(Expense).where(Expense.worker_id == w.id)).all()
            obligations = db.scalars(select(Obligation).where(Obligation.worker_id == w.id)).all()
            reserves = db.scalars(select(SavingsGoal).where(SavingsGoal.worker_id == w.id)).all()

            briefing = generate_daily_briefing(
                worker=w,
                earnings=list(earnings),
                expenses=list(expenses),
                obligations=list(obligations),
                reserves=list(reserves),
                as_of_date=local_date,
            )

            raw_msg = (
                briefing.insights[0].message
                if briefing.insights
                else "Daily check-in summary is ready to view inside ShiftShield."
            )
            body = sanitize_lockscreen_text(
                raw_msg, include_amounts=prefs.include_amounts_on_lock_screen
            )
            title = (
                "ShiftShield Daily Check-In"
                if not prefs.include_amounts_on_lock_screen
                else briefing.headline[:115]
            )

            row = WorkerNotification(
                id=uuid.uuid4(),
                worker_id=w.id,
                category="briefing",
                idempotency_key=idem_key,
                title=title,
                body_preview=body,
                channel=prefs.channel,
                status="delivered",
                attempts=1,
                scheduled_for=local_date,
                sent_at=cur_utc,
                created_at=cur_utc,
            )
            db.add(row)
            sent += 1

        release_scheduler_lease(db, job_name="daily_briefing_sweep", owner_id=owner_id, status="ok", now=cur_utc)
        db.commit()
    except Exception as exc:  # noqa: BLE001
        db.rollback()
        try:
            release_scheduler_lease(
                db,
                job_name="daily_briefing_sweep",
                owner_id=owner_id,
                status="error",
                error=type(exc).__name__,
                now=cur_utc,
            )
            db.commit()
        except Exception:  # noqa: BLE001
            db.rollback()
        raise

    return SchedulerSweepSummary(
        owner_id=owner_id,
        lease_acquired=True,
        workers_checked=len(workers),
        sent_count=sent,
        suppressed_count=suppressed,
        skipped_duplicate_count=dup,
    )
