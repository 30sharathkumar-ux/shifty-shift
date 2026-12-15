"""LangGraph financial copilot and confirmation endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.copilot import (
    CopilotConfirmEntriesRequest,
    CopilotConfirmEntriesResponse,
    CopilotQueryRequest,
    CopilotQueryResponse,
)
from app.services.copilot import confirm_proposed_entries, run_copilot_query
from app.services.ledger import IdempotencyKey

router = APIRouter(prefix="/copilot", tags=["copilot"])


@router.post("/query", response_model=CopilotQueryResponse)
def query_copilot(
    payload: CopilotQueryRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CopilotQueryResponse:
    """Route a worker query through the LangGraph supervisor and deterministic tools."""
    return run_copilot_query(db, worker=current_worker, request=payload)


@router.post("/confirm-entries", response_model=CopilotConfirmEntriesResponse, status_code=status.HTTP_201_CREATED)
def confirm_copilot_entries(
    payload: CopilotConfirmEntriesRequest,
    idempotency_key: IdempotencyKey = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CopilotConfirmEntriesResponse:
    """Persist user-confirmed earnings and expenses extracted by the copilot."""
    try:
        return confirm_proposed_entries(
            db, worker=current_worker, payload=payload, idempotency_key=idempotency_key
        )
    except ValueError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc
