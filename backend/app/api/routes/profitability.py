"""Work-session confirmation and historical profitability routes."""

from datetime import date
from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.routes.ledger import Current, Database, Limit, Offset, RequestKey
from app.models.ledger import WorkSession
from app.schemas import profitability as wire
from app.services import inbox, ledger, profitability, reconciliation

router = APIRouter(tags=["work-sessions", "profitability"])


@router.get("/work-sessions")
def sessions(worker: Current, db: Database, limit: Limit = 25, offset: Offset = 0) -> list[wire.SessionOut]:
    rows = db.scalars(select(WorkSession).where(WorkSession.worker_id == worker.id, WorkSession.voided_at.is_(None))
                      .order_by(WorkSession.work_date.desc(), WorkSession.id).offset(offset).limit(limit)).all()
    return [profitability.session_view(db, worker, row) for row in rows]


@router.get("/work-sessions/options")
def options(worker: Current, db: Database, source_id: UUID, work_date: date, session_id: UUID | None = None,
            limit: Limit = 25, offset: Offset = 0) -> list[wire.Entry]:
    return profitability.options(db, worker, source_id, work_date, session_id, limit, offset)


@router.get("/work-sessions/{session_id}")
def detail(session_id: UUID, worker: Current, db: Database) -> wire.SessionOut:
    return profitability.session_view(db, worker, profitability.owned_session(db, worker, session_id))


@router.post("/work-sessions", status_code=201)
def confirm(payload: wire.SessionInput, worker: Current, db: Database, key: RequestKey) -> wire.SessionOut:
    with inbox.mutation(db):
        reconciliation.serialize(db, worker.id)
        operation = ledger.claim_operation(db, worker.id, key, payload)
        if operation.result:
            row = profitability.owned_session(db, worker, UUID(operation.result["session_id"]))
        else:
            row = profitability.replace(db, worker, payload)
            operation.result = {"session_id": str(row.id)}
        return profitability.session_view(db, worker, row)


@router.post("/work-sessions/{session_id}/correct")
def correct(session_id: UUID, payload: wire.SessionUpdate, worker: Current, db: Database,
            key: RequestKey) -> wire.SessionOut:
    with inbox.mutation(db):
        reconciliation.serialize(db, worker.id)
        row = profitability.owned_session(db, worker, session_id)
        operation = ledger.claim_operation(db, worker.id, key, payload)
        if operation.result:
            if operation.result["session_id"] != str(session_id):
                raise HTTPException(409, "Conflicting idempotency key")
        else:
            profitability.replace(db, worker, payload, row=row)
            operation.result = {"session_id": str(row.id)}
        return profitability.session_view(db, worker, row)


@router.post("/work-sessions/{session_id}/void")
def void(session_id: UUID, payload: wire.SessionVoid, worker: Current, db: Database,
         key: RequestKey) -> wire.SessionOut:
    with inbox.mutation(db):
        reconciliation.serialize(db, worker.id)
        row = profitability.owned_session(db, worker, session_id)
        operation = ledger.claim_operation(db, worker.id, key, payload)
        if operation.result:
            if operation.result["session_id"] != str(session_id):
                raise HTTPException(409, "Conflicting idempotency key")
        else:
            profitability.void(db, worker, row, payload)
            operation.result = {"session_id": str(row.id)}
        return profitability.session_view(db, worker, row)


@router.get("/profitability")
def profitability_report(worker: Current, db: Database, start_date: date, end_date: date,
                         source_id: UUID | None = None, compare_source_id: UUID | None = None) -> wire.Report:
    if bool(source_id) != bool(compare_source_id) or (source_id is not None and source_id == compare_source_id):
        raise HTTPException(422, "Choose two different sources for matched observations")
    pair = (source_id, compare_source_id) if source_id and compare_source_id else None
    return profitability.report(db, worker, start_date, end_date, pair)
