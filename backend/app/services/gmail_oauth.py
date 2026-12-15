"""Bind authorization to a worker session, browser and single-use PKCE attempt."""
import base64
from datetime import timedelta
from hashlib import sha256
import secrets
import time
from uuid import uuid4

import httpx
from fastapi import HTTPException
from sqlalchemy import delete, select, update

from app.integrations.connectors import PermanentFailure, TransientFailure
from app.integrations.gmail import GmailAPI, GmailConnector, authorization_url, seal, unseal
from app.models.ledger import DataConnection, GmailOAuthAttempt
from app.models.tables import ConsentRecord, Worker, WorkerSession, utcnow
from app.services import inbox

COOKIE = "__Secure-shiftshield-gmail"
LIFETIME = 600


def digest(value):
    return sha256(value.encode()).hexdigest()


def begin(db, settings, worker, session):
    if not settings.gmail_allowed(worker.id):
        raise HTTPException(404)
    active = db.scalar(select(DataConnection.id).where(
        DataConnection.worker_id == worker.id, DataConnection.provider == "gmail",
        ((DataConnection.status == "active") | (DataConnection.encrypted_credential_ref.is_not(None))),
    ))
    if active:
        raise HTTPException(409)
    state, browser, verifier = (secrets.token_urlsafe(48) for _ in range(3))
    attempt_id = digest(state)
    challenge = base64.urlsafe_b64encode(sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    db.execute(delete(GmailOAuthAttempt).where(GmailOAuthAttempt.expires_at <= utcnow()))
    db.add(GmailOAuthAttempt(
        state_hash=attempt_id, worker_id=worker.id, session_id=session.id,
        browser_hash=digest(browser), verifier=seal(settings, attempt_id, verifier),
        expires_at=utcnow() + timedelta(seconds=LIFETIME),
    ))
    db.commit()
    return authorization_url(settings, state, challenge), browser


def complete(db, settings, state, browser, code):
    attempt_id = digest(state)
    attempt = db.execute(delete(GmailOAuthAttempt).where(
        GmailOAuthAttempt.state_hash == attempt_id, GmailOAuthAttempt.browser_hash == digest(browser),
        GmailOAuthAttempt.expires_at > utcnow(),
        GmailOAuthAttempt.worker_id == settings.gmail_worker_id,
    ).returning(GmailOAuthAttempt.session_id, GmailOAuthAttempt.worker_id, GmailOAuthAttempt.verifier)).first()
    db.commit()
    if not attempt or not code:
        raise HTTPException(400)
    with inbox.mutation(db):
        # Serialize simultaneous grants before exchanging either authorization code.
        db.execute(update(Worker).where(Worker.id == attempt.worker_id).values(id=Worker.id))
        if not valid_session(db, attempt.worker_id, attempt.session_id):
            raise HTTPException(400)
        if db.scalar(select(DataConnection.id).where(
            DataConnection.worker_id == attempt.worker_id, DataConnection.provider == "gmail",
            ((DataConnection.status == "active") | (DataConnection.encrypted_credential_ref.is_not(None))),
        )):
            raise HTTPException(409)
        try:
            verifier = unseal(settings, attempt_id, attempt.verifier)
            with httpx.Client(trust_env=False) as client:
                refresh = GmailAPI(settings, client).exchange(code, verifier)
        except PermanentFailure:
            raise HTTPException(403) from None
        except TransientFailure:
            raise HTTPException(503) from None
        if not valid_session(db, attempt.worker_id, attempt.session_id):
            raise HTTPException(400)
        consent = ConsentRecord(
            id=uuid4(), worker_id=attempt.worker_id, data_source="Gmail (fixture)",
            purpose="Review financial notices from the designated fictional Gmail account",
            data_categories=["financial_receipt"], consent_status="granted",
        )
        db.add(consent)
        db.flush()
        connection = DataConnection(
            id=uuid4(), worker_id=consent.worker_id, consent_id=consent.id, provider="gmail",
            scope="gmail_readonly", created_at=utcnow(), status="active",
        )
        connection.encrypted_credential_ref = seal(
            settings, f"gmail:{connection.worker_id}:{connection.id}", refresh,
        )
        db.add(connection)
        inbox.audit(db, connection, "gmail_connected")


def valid_session(db, worker_id, session_id):
    return db.scalar(select(WorkerSession.id).where(
        WorkerSession.worker_id == worker_id, WorkerSession.id == session_id,
        WorkerSession.expires_at > int(time.time()), WorkerSession.revoked_at.is_(None),
    )) is not None


def revoke_remote(db, settings, connection):
    """A locally revoked grant cannot sync, even while remote revocation is pending."""
    if connection.provider != "gmail" or not connection.encrypted_credential_ref:
        return
    try:
        GmailConnector(settings, connection).revoke(connection.id)
    except (TransientFailure, PermanentFailure):
        raise HTTPException(503) from None
    connection.encrypted_credential_ref = None
    db.commit()
