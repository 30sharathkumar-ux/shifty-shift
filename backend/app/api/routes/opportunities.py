"""Authenticated read-only GigFinder endpoint."""

from fastapi import APIRouter, HTTPException, Request

from app.api.routes.ledger import Current, Database
from app.models.tables import utcnow
from app.schemas import opportunities as wire
from app.services import opportunities

router = APIRouter(tags=["opportunities"])


@router.get("/opportunities")
def opportunity_feed(request: Request, worker: Current, db: Database,
                     view: wire.View = "history") -> wire.Feed:
    if set(request.query_params) - {"view"}:
        raise HTTPException(422, "Only the opportunity view filter is supported")
    settings = request.app.state.settings
    simulation_available = bool(settings.local and settings.demo_enabled and worker.is_synthetic)
    return opportunities.feed(db, worker, utcnow(), view, simulation_available=simulation_available)
