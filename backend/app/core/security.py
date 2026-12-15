"""Signed ShiftShield sessions with server-side expiry and revocation."""

import time
import uuid

import jwt
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.tables import Worker, WorkerSession


class InvalidCredentials(Exception):
    """Authentication failed. Never forward token parsing details."""


def _session_issuer(settings: Settings) -> str:
    return f"shiftshield:{settings.app_env}:{settings.auth0_issuer}:{settings.auth0_audience}"


def start_session(
    db: Session,
    worker: Worker,
    settings: Settings,
    *,
    provider_digest: str | None = None,
    provider_expiry: int | None = None,
) -> WorkerSession:
    now = int(time.time())
    expires = now + settings.auth_token_ttl_seconds
    if provider_expiry is not None:
        expires = min(expires, provider_expiry)
    if expires <= now:
        raise InvalidCredentials
    # Retain revoked exchanges until the original access token is unusable.
    db.execute(delete(WorkerSession).where(WorkerSession.retain_until <= now))
    session = WorkerSession(
        worker_id=worker.id,
        issued_at=now,
        expires_at=expires,
        provider_digest=provider_digest,
        retain_until=provider_expiry or expires,
    )
    db.add(session)
    db.flush()
    return session


def session_token(session: WorkerSession, settings: Settings) -> str:
    if session.revoked_at is not None or session.expires_at <= time.time():
        raise InvalidCredentials
    return jwt.encode(
        {
            "iss": _session_issuer(settings),
            "aud": "shiftshield-api",
            "sub": str(session.worker_id),
            "jti": str(session.id),
            "iat": session.issued_at,
            "exp": session.expires_at,
        },
        settings.auth_secret_key,
        algorithm="HS256",
    )


def authenticate(db: Session, token: str, settings: Settings) -> WorkerSession:
    if len(token) > 2048 or not token.isascii():
        raise InvalidCredentials
    try:
        claims = jwt.decode(
            token,
            settings.auth_secret_key,
            algorithms=["HS256"],
            issuer=_session_issuer(settings),
            audience="shiftshield-api",
            options={"require": ["sub", "jti", "iat", "exp"], "strict_aud": True},
        )
        worker_id = uuid.UUID(claims["sub"])
        session_id = uuid.UUID(claims["jti"])
    except (jwt.PyJWTError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        raise InvalidCredentials from exc

    session = db.scalar(
        select(WorkerSession).where(
            WorkerSession.id == session_id,
            WorkerSession.worker_id == worker_id,
            WorkerSession.revoked_at.is_(None),
            WorkerSession.expires_at > int(time.time()),
        )
    )
    if session is None or (session.provider_digest is None) != settings.local:
        raise InvalidCredentials
    if claims["iat"] != session.issued_at or claims["exp"] != session.expires_at:
        raise InvalidCredentials
    if settings.local and not settings.demo_enabled:
        raise InvalidCredentials
    return session
