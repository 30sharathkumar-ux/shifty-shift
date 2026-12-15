"""Synthetic demo profile seeding and switcher endpoints for local evaluation."""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.config import Settings
from app.core.security import session_token, start_session
from app.models.tables import Worker
from app.schemas.worker import DemoProfileSummary, WorkerOut
from app.services.seed_profiles import DEMO_IDS, seed_synthetic_profiles

router = APIRouter(prefix="/demo", tags=["demo"])


def _to_demo_summaries(
    db: Session, workers: list[Worker], settings: Settings
) -> list[DemoProfileSummary]:
    ids = [w.id for w in workers]
    loaded = db.scalars(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id.in_(ids), Worker.is_synthetic.is_(True), Worker.external_auth_id.in_(DEMO_IDS))
        .order_by(Worker.external_auth_id.asc())
    ).all()
    summaries = [
        DemoProfileSummary(
            worker=WorkerOut.model_validate(w),
            access_token=session_token(start_session(db, w, settings), settings),
            note="Synthetic demo profile (data is illustrative, not from live platform APIs)",
        )
        for w in loaded
    ]
    db.commit()
    return summaries


@router.post("/profiles/seed", response_model=list[DemoProfileSummary], status_code=status.HTTP_200_OK)
def seed_demo_profiles(request: Request, db: Session = Depends(get_db)) -> list[DemoProfileSummary]:
    """Idempotently seed the 3 representative synthetic gig-worker profiles."""
    workers = seed_synthetic_profiles(db)
    return _to_demo_summaries(db, workers, request.app.state.settings)


@router.get("/profiles", response_model=list[DemoProfileSummary])
def list_demo_profiles(request: Request, db: Session = Depends(get_db)) -> list[DemoProfileSummary]:
    """List synthetic demo profiles (seeding them first if absent)."""
    workers = db.scalars(select(Worker).where(
        Worker.is_synthetic.is_(True), Worker.external_auth_id.in_(DEMO_IDS)
    )).all()
    if len(workers) < len(DEMO_IDS):
        workers = seed_synthetic_profiles(db)
    return _to_demo_summaries(db, list(workers), request.app.state.settings)
