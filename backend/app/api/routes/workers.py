"""Worker onboarding and profile endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.core.security import session_token, start_session
from app.models.tables import Worker, WorkerCategory
from app.schemas.worker import (
    WorkerCreate,
    WorkerOnboardingResponse,
    WorkerOut,
    WorkerPreferencesUpdate,
    WorkerUpdate,
)
from app.services.audit import record_audit_event

router = APIRouter(prefix="/workers", tags=["workers"])
local_router = APIRouter(prefix="/workers", tags=["development"])


@local_router.post("", response_model=WorkerOnboardingResponse, status_code=status.HTTP_201_CREATED)
def onboard_worker(
    payload: WorkerCreate, request: Request, db: Session = Depends(get_db)
) -> WorkerOnboardingResponse:
    """Create an isolated local test profile, separate from the shared personas."""
    if payload.external_auth_id.startswith("demo-"):
        raise HTTPException(409, "Reserved demo identifier")
    existing = db.scalar(
        select(Worker).where(Worker.external_auth_id == payload.external_auth_id)
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A worker with this external_auth_id already exists",
        )

    worker = Worker(
        name=payload.name,
        external_auth_id=payload.external_auth_id,
        preferred_language=payload.preferred_language,
        is_synthetic=True,
    )
    db.add(worker)
    db.flush()

    seen_categories: set[str] = set()
    for cat in payload.categories:
        if cat.category.value in seen_categories:
            continue
        seen_categories.add(cat.category.value)
        db.add(
            WorkerCategory(
                worker_id=worker.id,
                category=cat.category.value,
                description=cat.description,
            )
        )

    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="worker_onboarded",
        resource_type="worker",
        resource_id=str(worker.id),
        event_metadata={"preferred_language": worker.preferred_language},
    )
    settings = request.app.state.settings
    token = session_token(start_session(db, worker, settings), settings)
    loaded = db.scalar(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id == worker.id)
    )
    db.commit()
    return WorkerOnboardingResponse(
        worker=WorkerOut.model_validate(loaded),
        access_token=token,
    )


@router.get("/me", response_model=WorkerOut)
def get_my_profile(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Return the authenticated worker's profile and selected categories."""
    loaded = db.scalar(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id == current_worker.id)
    )
    return WorkerOut.model_validate(loaded)


@router.patch("/me", response_model=WorkerOut)
def update_my_profile(
    payload: WorkerUpdate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Update display name, language preference, or worker categories."""
    worker = db.scalar(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id == current_worker.id)
    )
    if payload.name is not None:
        worker.name = payload.name
    if payload.preferred_language is not None:
        worker.preferred_language = payload.preferred_language
    if payload.categories is not None:
        worker.categories.clear()
        db.flush()
        seen: set[str] = set()
        for cat in payload.categories:
            if cat.category.value in seen:
                continue
            seen.add(cat.category.value)
            worker.categories.append(
                WorkerCategory(
                    worker_id=worker.id,
                    category=cat.category.value,
                    description=cat.description,
                )
            )

    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="worker_updated",
        resource_type="worker",
        resource_id=str(worker.id),
    )
    db.commit()
    db.refresh(worker)
    return WorkerOut.model_validate(worker)


@router.patch("/me/preferences", response_model=WorkerOut)
def update_my_preferences(
    payload: WorkerPreferencesUpdate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Update Income Shock Radar threshold and bill horizon preferences."""
    worker = db.scalar(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id == current_worker.id)
    )
    if payload.shock_drop_threshold_pct is not None:
        worker.shock_drop_threshold_pct = payload.shock_drop_threshold_pct
    if payload.obligation_horizon_days is not None:
        worker.obligation_horizon_days = payload.obligation_horizon_days

    record_audit_event(
        db,
        worker_id=worker.id,
        actor_type="worker",
        event_type="worker_preferences_updated",
        resource_type="worker",
        resource_id=str(worker.id),
        event_metadata={
            "shock_drop_threshold_pct": str(worker.shock_drop_threshold_pct),
            "obligation_horizon_days": worker.obligation_horizon_days,
        },
    )
    db.commit()
    db.refresh(worker)
    return WorkerOut.model_validate(worker)


@router.get("/{worker_id}", response_model=WorkerOut)
def get_worker_by_id(
    worker_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> WorkerOut:
    """Fetch worker profile by ID, strictly enforcing owner access control."""
    ensure_worker_access(worker_id, current_worker)
    loaded = db.scalar(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id == worker_id)
    )
    return WorkerOut.model_validate(loaded)
