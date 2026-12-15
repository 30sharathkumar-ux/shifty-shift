"""Authentication and ownership dependencies."""

import re
import uuid

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import InvalidCredentials, authenticate
from app.models.tables import Worker, WorkerSession


def bearer_token(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(HTTPBearer(auto_error=False)),
) -> str:
    if (
        credentials is None
        or len(request.headers.getlist("authorization")) != 1
        or len(credentials.credentials) > 16384
        or not re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+", credentials.credentials)
    ):
        raise InvalidCredentials
    return credentials.credentials


def get_current_session(
    request: Request,
    token: str = Depends(bearer_token),
    db: Session = Depends(get_db),
) -> WorkerSession:
    return authenticate(db, token, request.app.state.settings)


def get_current_worker(
    request: Request,
    session: WorkerSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> Worker:
    worker = db.get(Worker, session.worker_id)
    if worker is None or worker.is_synthetic != request.app.state.settings.local:
        raise InvalidCredentials
    return worker


def ensure_worker_access(target_worker_id: uuid.UUID, current_worker: Worker) -> None:
    if target_worker_id != current_worker.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
