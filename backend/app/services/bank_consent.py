"""Lifecycle for worker-scoped, synthetic deposit consent."""

from datetime import timedelta
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select, update

from app.integrations.account_aggregator import DepositGrant
from app.models.ledger import DataConnection
from app.models.ledger_backfill_v1 import utc
from app.models.tables import ConsentRecord, Worker, utcnow
from app.schemas.bank import BANK_PROVIDERS, BankConsentRequest
from app.services import inbox

BANK_SOURCE_NAMES = {"bank_statement": "Synthetic bank statement", "aa_fixture": "Simulated Account Aggregator"}


def latest_connection(db, worker, channel):
    return db.scalar(select(DataConnection).where(
        DataConnection.worker_id == worker.id, DataConnection.provider == channel,
    ).order_by(DataConnection.created_at.desc(), DataConnection.id).limit(1))


def consent_range(record):
    # The service stores the requested period with the consent categories as
    # namespaced policy attributes so no credential or provider token is needed.
    _, start, end = record.data_categories
    return BankConsentRequest(from_date=start, to_date=end)


def begin(db, worker, channel, selection):
    # Serialize creation and renewal for each owner. Revoke the old connection
    # under its lock before a replacement can process any duplicate evidence.
    db.execute(update(Worker).where(Worker.id == worker.id).values(is_synthetic=Worker.is_synthetic))
    now = utcnow()
    existing = latest_connection(db, worker, channel)
    if existing and existing.status == "active":
        consent = inbox.owned(db, worker, ConsentRecord, existing.consent_id)
        if utc(existing.expires_at) > now and consent.consent_status in {"pending", "granted"}:
            if consent_range(consent) != selection:
                raise HTTPException(409)
            return existing
        inbox.revoke_connections(db, worker.id, connection_id=existing.id)
    consent = ConsentRecord(
        id=uuid4(), worker_id=worker.id, data_source=BANK_SOURCE_NAMES[channel],
        purpose=BANK_PROVIDERS[channel],
        data_categories=["synthetic_deposit_transactions", selection.from_date.isoformat(), selection.to_date.isoformat()],
        consent_status="pending" if channel == "aa_fixture" else "granted",
    )
    db.add(consent)
    db.flush()
    connection = DataConnection(
        id=uuid4(), worker_id=worker.id, consent_id=consent.id, provider=channel,
        scope=BANK_PROVIDERS[channel], status="active", created_at=now,
        expires_at=now + (timedelta(minutes=15) if channel == "aa_fixture" else timedelta(hours=24)),
    )
    db.add(connection)
    inbox.audit(db, connection, "bank_consent_initiated" if channel == "aa_fixture" else "bank_consent_granted")
    return connection


def approve(db, worker, connection_id):
    connection = inbox.owned(db, worker, DataConnection, connection_id)
    if connection.provider != "aa_fixture":
        raise HTTPException(409)
    # Revocation updates the consent before the connection. Keep that order.
    locked = db.execute(update(ConsentRecord).where(
        ConsentRecord.id == connection.consent_id, ConsentRecord.worker_id == worker.id,
        ConsentRecord.revoked_at.is_(None), ConsentRecord.consent_status.in_(("pending", "granted")),
    ).values(consent_status=ConsentRecord.consent_status))
    if locked.rowcount != 1:
        raise HTTPException(409)
    consent = inbox.owned(db, worker, ConsentRecord, connection.consent_id)
    now = utcnow()
    changed = db.execute(update(DataConnection).where(
        DataConnection.id == connection.id, DataConnection.worker_id == worker.id,
        DataConnection.provider == "aa_fixture", DataConnection.status == "active",
        DataConnection.expires_at > now,
    ).values(status="active").execution_options(synchronize_session=False))
    if changed.rowcount != 1:
        raise HTTPException(409)
    if consent.consent_status == "pending":
        consent.consent_status = "granted"
        consent.granted_at = now
        connection.expires_at = now + timedelta(hours=1)
        inbox.audit(db, connection, "bank_consent_granted")
    return connection


def deposit_grant(db, worker, connection):
    consent = inbox.owned(db, worker, ConsentRecord, connection.consent_id)
    period = consent_range(consent)
    return DepositGrant(consent.id, worker.id, period.from_date, period.to_date, utc(connection.expires_at))
