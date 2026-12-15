"""Production identity exchange and worker-scoped session management."""

import time
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import bearer_token, get_current_session, get_current_worker
from app.core.database import get_db
from app.core.security import InvalidCredentials, session_token, start_session
from app.integrations.auth0 import VerifiedIdentity
from app.models.tables import Worker, WorkerIdentity, WorkerSession
from app.schemas.worker import WorkerOnboardingResponse, WorkerOut

router = APIRouter(prefix="/auth", tags=["sessions"])
provider_router = APIRouter(prefix="/auth", tags=["sessions"])


class SessionInfo(BaseModel):
    id: uuid.UUID
    issued_at: int
    expires_at: int
    current: bool


def _provider_worker(db: Session, identity: VerifiedIdentity) -> Worker:
    binding = db.get(WorkerIdentity, (identity.issuer, identity.subject))
    if binding:
        worker = db.get(Worker, binding.worker_id)
        if worker is None or worker.is_synthetic:
            raise InvalidCredentials
        return worker

    # Never link a verified user by matching a legacy, client-supplied external ID.
    worker = Worker(external_auth_id=str(uuid.uuid4()), is_synthetic=False)
    db.add(worker)
    db.flush()
    db.add(WorkerIdentity(issuer=identity.issuer, subject=identity.subject, worker_id=worker.id))
    db.flush()
    db.refresh(worker)
    return worker


@provider_router.post("/session")
def exchange_access_token(
    request: Request,
    token: str = Depends(bearer_token),
    db: Session = Depends(get_db),
) -> WorkerOnboardingResponse:
    """Exchange a verified Auth0 API token. Retrying cannot revive a revoked session."""
    identity = request.app.state.identity_provider.verify(token)
    settings = request.app.state.settings
    for attempt in range(2):
        try:
            worker = _provider_worker(db, identity)
            session = db.scalar(
                select(WorkerSession).where(WorkerSession.provider_digest == identity.digest)
            )
            if session is None:
                session = start_session(
                    db, worker, settings,
                    provider_digest=identity.digest, provider_expiry=identity.expiry,
                )
            if session.worker_id != worker.id:
                raise InvalidCredentials
            result = WorkerOnboardingResponse(
                worker=WorkerOut.model_validate(worker), access_token=session_token(session, settings)
            )
            db.commit()
            return result
        except IntegrityError:
            # A concurrent first login may have inserted the binding or session.
            db.rollback()
            if attempt:
                raise
    raise InvalidCredentials


@router.get("/sessions")
def list_sessions(
    worker: Worker = Depends(get_current_worker),
    current: WorkerSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> list[SessionInfo]:
    rows = db.scalars(
        select(WorkerSession).where(
            WorkerSession.worker_id == worker.id,
            WorkerSession.revoked_at.is_(None),
            WorkerSession.expires_at > int(time.time()),
        ).order_by(WorkerSession.issued_at.desc())
    )
    return [
        SessionInfo(id=row.id, issued_at=row.issued_at, expires_at=row.expires_at,
                    current=row.id == current.id)
        for row in rows
    ]


@router.delete("/sessions/{session_id}", status_code=204)
def revoke_session(
    session_id: uuid.UUID,
    worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> Response:
    result = db.execute(
        update(WorkerSession)
        .where(WorkerSession.worker_id == worker.id, WorkerSession.id == session_id)
        .values(revoked_at=int(time.time()))
    )
    if not result.rowcount:
        raise HTTPException(404, "Session not found")
    db.commit()
    return Response(status_code=204)


@router.post("/logout", status_code=204)
def logout(
    current: WorkerSession = Depends(get_current_session),
    worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> Response:
    return revoke_session(current.id, worker, db)
