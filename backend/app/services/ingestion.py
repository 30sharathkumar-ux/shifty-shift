"""SQL-backed inbox work. No in-process queue or worker-local retry state."""

from datetime import timedelta
from hashlib import sha256
import logging
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import IntegrityError, OperationalError

from app.integrations.connectors import connector, Page, PermanentFailure, TransientFailure
from app.integrations.gmail import BackfillLimit, GmailConnector, GrantExpired
from app.integrations.account_aggregator import MockDepositProvider, collect_deposits
from app.core.config import get_settings
from app.models.ledger import DataConnection, FinancialEvidence, IngestionJob as Job
from app.models.tables import Worker, utcnow
from app.schemas.jobs import QueueEvent, SyncRequest
from app.schemas.bank import BANK_PROVIDERS
from app.services import inbox
from app.services.bank_consent import deposit_grant
from app.services.ledger import content_hash
from app.services.selections import MAX_BATCH, selected_events

ATTEMPTS = 3
LEASE_SECONDS = 45
logger = logging.getLogger(__name__)


def enqueue(db, worker, connection_id, request, key, *, provider="synthetic", events=None):
    connection = inbox.require_active(
        db, worker, connection_id, getattr(request, "source_id", None), provider=provider,
    )
    # Refresh the cursor after acquiring the connection lock.
    db.refresh(connection)
    kind = "sync" if isinstance(request, SyncRequest) else request.kind
    if kind == "sms":
        kind = "message"
    key_hash = sha256(key.encode()).hexdigest()
    digest = sha256(f"{connection_id}:{kind}:{content_hash(request)}".encode()).hexdigest()
    prior = db.scalar(select(Job).where(Job.worker_id == worker.id, Job.key_hash == key_hash))
    if prior:
        if prior.request_hash != digest:
            raise HTTPException(409)
        return prior
    if kind == "sync":
        payload = {"scenario": request.scenario}
    else:
        events = selected_events(db, worker, request) if events is None else events
        payload = {"events": [event.model_dump(mode="json") for event in events]}
    now = utcnow()
    job = Job(
        id=uuid4(), connection_id=connection_id, worker_id=worker.id, kind=kind,
        key_hash=key_hash, request_hash=digest, payload=payload, status="queued",
        attempts=0, available_at=now, created_at=now, processed=0,
        cursor=connection.cursor if kind == "sync" else None,
    )
    db.add(job)
    inbox.audit(db, job, "ingestion_queued")
    return job


def finish(job, status, error=None):
    job.status = status
    job.error_category = error
    job.lease_id = job.lease_until = None
    job.payload = {}
    job.cursor = None
    job.finished_at = utcnow()


def claim(db):
    """Compare and swap a due job or recover a crashed worker's expired lease."""
    now = utcnow()
    due = or_(
        and_(Job.status.in_(("queued", "retry")), Job.available_at <= now),
        and_(Job.status == "running", Job.lease_until <= now),
    )
    job_id = db.scalar(select(Job.id).where(due).order_by(Job.available_at, Job.id).limit(1))
    if job_id is None:
        return None
    lease = uuid4()
    changed = db.execute(update(Job).where(Job.id == job_id, due, Job.attempts < ATTEMPTS).values(
        status="running", lease_id=lease, lease_until=now + timedelta(seconds=LEASE_SECONDS),
        attempts=Job.attempts + 1, error_category=None,
    ))
    if changed.rowcount != 1:
        db.execute(update(Job).where(Job.id == job_id, due, Job.attempts >= ATTEMPTS).values(
            status="dead_letter", error_category="lease_expired", lease_id=None, lease_until=None,
            finished_at=now, payload={}, cursor=None,
        ))
        db.commit()
        return None
    db.commit()
    return job_id, lease


def leased(db, job_id, lease):
    return db.scalar(select(Job).where(
        Job.id == job_id, Job.status == "running", Job.lease_id == lease,
        Job.lease_until > utcnow(),
    ).execution_options(populate_existing=True))


def process(db, job_id, lease, settings=None):
    job = leased(db, job_id, lease)
    if job is None:
        return
    worker = db.get(Worker, job.worker_id)
    if not worker:
        raise HTTPException(403)
    settings = settings or get_settings()
    connection = inbox.owned(db, worker, DataConnection, job.connection_id)
    gmail = connection.provider == "gmail"
    if gmail:
        if job.kind != "sync" or worker.is_synthetic or not settings.gmail_allowed(worker.id):
            raise HTTPException(403)
    elif not worker.is_synthetic or not settings.demo_enabled:
        raise HTTPException(403)
    # Lock connection first, like revoke. Refresh the lease after waiting for it.
    inbox.require_active(db, worker, job.connection_id, None, provider=connection.provider)
    connection = inbox.owned(db, worker, DataConnection, job.connection_id)
    job = leased(db, job_id, lease)
    if job is None:
        db.rollback()
        return
    rotated_credential = None
    if job.kind == "sync":
        if connection.cursor != job.cursor:
            page = Page([], connection.cursor)  # another job already consumed this page
        elif connection.provider == "aa_fixture":
            page = collect_deposits(
                MockDepositProvider(), deposit_grant(db, worker, connection),
                connection.id, job.cursor,
            )
        else:
            adapter = GmailConnector(settings, connection) if gmail else connector(
                connection.provider, job.payload["scenario"],
            )
            page = adapter.sync(connection.id, job.cursor, job.attempts)
            if gmail:
                rotated_credential = adapter.rotated_credential
    else:
        page = Page([QueueEvent.model_validate(row) for row in job.payload["events"]], None)
    if len(page.events) > MAX_BATCH:
        raise PermanentFailure()
    previously_seen = set()
    if gmail and page.events:
        # A new consent creates a new connection. The verified mailbox and
        # message identity stay stable so reauthorization cannot repost a receipt.
        previously_seen = set(db.scalars(select(FinancialEvidence.external_id).join(
            DataConnection, and_(DataConnection.id == FinancialEvidence.connection_id,
                                 DataConnection.worker_id == FinancialEvidence.worker_id),
        ).where(
            DataConnection.worker_id == worker.id, DataConnection.provider == "gmail",
            FinancialEvidence.external_id.in_([event.external_id for event in page.events]),
        )))
    for event in page.events:
        if event.connection_id != connection.id:
            raise PermanentFailure()
        if gmail:
            if event.external_id not in previously_seen:
                inbox.ingest(db, worker, event, None, provider="gmail")
        elif connection.provider in BANK_PROVIDERS:
            inbox.ingest(db, worker, event, None, provider=connection.provider)
        else:
            inbox.ingest(db, worker, event, None)
        db.flush()
    if connection.provider in BANK_PROVIDERS:
        inbox.require_active(db, worker, connection.id, None, provider=connection.provider)
    # Fence stale completions. Any staged writes roll back if a new worker won.
    fenced = db.execute(update(Job).where(
        Job.id == job_id, Job.status == "running", Job.lease_id == lease,
        Job.lease_until > utcnow(),
    ).values(processed=len(page.events)).execution_options(synchronize_session=False))
    if fenced.rowcount != 1:
        db.rollback()
        return
    if job.kind == "sync":
        connection.cursor = page.cursor
        connection.last_synced_at = utcnow()
        if rotated_credential:
            connection.encrypted_credential_ref = rotated_credential
    finish(job, "succeeded")
    db.commit()


def run_one(factory, settings=None):
    with factory() as db:
        identity = claim(db)
        if not identity:
            return False
        try:
            process(db, *identity, settings=settings)
            return True
        except (TransientFailure, TimeoutError, ConnectionError, OperationalError):
            category = "temporary"
        except HTTPException as exc:
            category = "conflict" if exc.status_code == 409 else "access_denied"
        except GrantExpired:
            category = "gmail_grant_expired"
        except BackfillLimit:
            category = "gmail_page_limit"
        except (PermanentFailure, ValueError, IntegrityError):
            category = "invalid_event"
        except Exception:
            category = "internal"
        db.rollback()
        job_id, lease = identity
        locked = db.execute(update(Job).where(
            Job.id == job_id, Job.status == "running", Job.lease_id == lease,
            Job.lease_until > utcnow(),
        ).values(error_category=category).execution_options(synchronize_session=False))
        if locked.rowcount != 1:
            return True
        job = db.get(Job, job_id, populate_existing=True)
        if category == "temporary" and job.attempts < ATTEMPTS:
            job.status = "retry"
            job.error_category = category
            job.available_at = utcnow() + timedelta(seconds=2 ** job.attempts)
            job.lease_id = job.lease_until = None
        else:
            finish(job, "dead_letter", category)
            inbox.audit(db, job, "ingestion_dead_letter")
        db.commit()
        return True


def drain(factory, settings=None):
    try:
        for _ in range(4):
            if not run_one(factory, settings):
                break
    except Exception:
        # Failed database access is retried on the next tick or via lease recovery.
        logger.error("Ingestion runner interrupted")
