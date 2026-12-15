"""Worker-owned settlement tracking and local complaint drafts."""

from uuid import UUID

from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from app.api.routes.ledger import Current, Database, Limit, Offset, RequestKey
from app.models.ledger import PlatformSettlement
from app.schemas import settlements as wire
from app.schemas.safety import GrievanceTicketOut
from app.services import inbox, ledger, reconciliation, settlements, trust_bundle

router = APIRouter(prefix="/settlements", tags=["settlements"])


def owned(db, worker, id):
    return inbox.owned(db, worker, PlatformSettlement, id)


def detail(db, worker, row):
    return settlements.view(db, worker, row, reconciliation.allocations(db, worker.id), include_history=True)


@router.get("")
def list_settlements(worker: Current, db: Database, limit: Limit = 25, offset: Offset = 0) -> list[wire.SettlementOut]:
    rows = db.scalars(select(PlatformSettlement).where(PlatformSettlement.worker_id == worker.id)
        .order_by(PlatformSettlement.due_date.desc(), PlatformSettlement.id).offset(offset).limit(limit)).all()
    pairs = reconciliation.allocations(db, worker.id)
    return [settlements.view(db, worker, row, pairs) for row in rows]


@router.get("/options")
def options(worker: Current, db: Database, limit: Limit = 25, offset: Offset = 0) -> list[wire.EarningOption]:
    return settlements.options(db, worker, limit, offset)


@router.post("", status_code=201)
def create(payload: wire.Create, worker: Current, db: Database, key: RequestKey) -> wire.SettlementOut:
    with inbox.mutation(db):
        reconciliation.serialize(db, worker.id)
        operation = ledger.claim_operation(db, worker.id, key, payload)
        if operation.result:
            return detail(db, worker, owned(db, worker, UUID(operation.result["id"])))
        row = settlements.create(db, worker, payload)
        operation.result = {"id": str(row.id)}
        return detail(db, worker, row)


@router.get("/{settlement_id}")
def get_detail(settlement_id: UUID, worker: Current, db: Database) -> wire.SettlementOut:
    return detail(db, worker, owned(db, worker, settlement_id))


@router.get("/{settlement_id}/statement-options")
def statements(settlement_id: UUID, worker: Current, db: Database,
               limit: Limit = 25, offset: Offset = 0) -> list[wire.RevisionOption]:
    return settlements.available_revisions(db, worker, owned(db, worker, settlement_id), limit, offset)


@router.post("/{settlement_id}/update")
def update(settlement_id: UUID, payload: wire.Update, request: Request,
           worker: Current, db: Database, key: RequestKey) -> wire.SettlementOut:
    with inbox.mutation(db):
        reconciliation.serialize(db, worker.id)
        row = owned(db, worker, settlement_id)
        operation = ledger.claim_operation(db, worker.id, key, payload)
        if operation.result:
            if operation.result["id"] != str(settlement_id):
                raise HTTPException(409, "Conflicting idempotency key")
            return detail(db, worker, row)
        settlements.apply_update(db, worker, row, payload, request.app.state.settings.gmail_allowed(worker.id))
        operation.result = {"id": str(row.id)}
        return detail(db, worker, row)


@router.get("/{settlement_id}/dispute")
def preview_dispute(settlement_id: UUID, worker: Current, db: Database) -> wire.Draft:
    return trust_bundle.preview_settlement_draft(detail(db, worker, owned(db, worker, settlement_id)))


@router.post("/{settlement_id}/dispute", status_code=201)
def save_dispute(settlement_id: UUID, payload: wire.ConfirmDraft,
                 worker: Current, db: Database, key: RequestKey) -> GrievanceTicketOut:
    with inbox.mutation(db):
        reconciliation.serialize(db, worker.id)
        row = owned(db, worker, settlement_id)
        operation = ledger.claim_operation(db, worker.id, key, payload)
        if operation.result:
            if operation.result["id"] != str(settlement_id):
                raise HTTPException(409, "Conflicting idempotency key")
            ticket_id = operation.result["ticket_id"]
        else:
            view = detail(db, worker, row)
            draft = trust_bundle.preview_settlement_draft(view)
            ticket_id = trust_bundle.save_settlement_draft(db, worker, row, draft, payload, view.difference)
            settlements.audit(db, row, "complaint_draft_saved", reason="worker_confirmed")
            operation.result = {"id": str(settlement_id), "ticket_id": ticket_id}
        return next(item for item in trust_bundle.list_grievance_tickets(db, worker_id=worker.id)
                    if item.ticket_id == ticket_id)
