"""Atomic posting, replay and voiding for the existing ledger writers."""

from hashlib import sha256
import json
from typing import Annotated
import uuid

from fastapi import Header, HTTPException
from pydantic import BaseModel
from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ledger import CanonicalTransaction, LedgerOperation, LedgerProjection
from app.models.ledger_backfill_v1 import event_values, projection_values, utc
from app.models.tables import Earning, Expense, Worker, utcnow
from app.services.audit import record_audit_event
from app.schemas.csv_import import CsvImportCommitRequest

IdempotencyKey = Annotated[
    str | None, Header(alias="Idempotency-Key", pattern=r"^[a-zA-Z0-9_.:-]{1,128}$")
]


def content_hash(payload: BaseModel) -> str:
    fields = payload.model_dump(mode="json")
    # Keep existing, immediate CSV receipts replayable across the 0005 upgrade.
    if isinstance(payload, CsvImportCommitRequest) and payload.connection_id is None:
        fields.pop("connection_id")
    # Optional provenance annotations do not alter existing evidence identities.
    if fields.get("facts") is None or "parser" in fields:
        fields.pop("facts", None)
    fields.pop("csv_bonus", None)
    # Preserve Phase 03 request and evidence fingerprints for ordinary documents.
    if fields.get("kind") == "document" and fields.get("settlement") is None:
        fields.pop("settlement", None)
    if fields.get("confidence") is None:
        fields.pop("confidence", None)
    if fields.get("bank") is None:
        fields.pop("bank", None)
    breakdown = fields.get("breakdown")
    if isinstance(breakdown, dict) and breakdown.get("settlement") is None:
        breakdown.pop("settlement", None)
    normalized = json.dumps(fields, sort_keys=True, separators=(",", ":"))
    return sha256(normalized.encode()).hexdigest()


def claim_operation(
    db: Session, worker_id: uuid.UUID, key: str | None, payload: BaseModel
) -> LedgerOperation | None:
    """Reserve a key before mutation. The receipt commits with the posting."""
    if key is None:
        return None
    key_hash = sha256(key.encode()).hexdigest()
    digest = sha256(f"{type(payload).__name__}:{content_hash(payload)}".encode()).hexdigest()
    prior = db.get(LedgerOperation, (worker_id, key_hash))
    if prior is None:
        operation = LedgerOperation(
            worker_id=worker_id, key_hash=key_hash, request_hash=digest, result={},
        )
        db.add(operation)
        try:
            db.flush()
            return operation
        except IntegrityError:
            # Another request may have committed after the first lookup.
            db.rollback()
            prior = db.get(LedgerOperation, (worker_id, key_hash))
    if prior is None or prior.request_hash != digest or not prior.result:
        raise HTTPException(409, "Conflicting idempotency key")
    return prior


def replay_record(db: Session, operation: LedgerOperation, model):
    record = db.scalar(select(model).where(
        model.worker_id == operation.worker_id, model.id == uuid.UUID(operation.result["id"]),
    ))
    if record is None:
        raise HTTPException(409, "Original entry has been voided")
    return record


def post_records(
    db: Session, worker: Worker, records: list[Earning | Expense], *, recorded_via: str = "worker_entry",
) -> list[uuid.UUID]:
    """Post a batch and its one-to-one legacy projections in the caller's transaction."""
    if not records:
        return []
    events, links = [], []
    for record in records:
        if record.worker_id != worker.id:
            raise ValueError("Invalid ledger owner")
        record.id = record.id or uuid.uuid4()
        record.created_at = record.created_at or utcnow()
        earning = isinstance(record, Earning)
        if earning:
            record.earned_at = utc(record.earned_at)
            if record.payout_at is not None:
                record.payout_at = utc(record.payout_at)
        else:
            record.spent_at = utc(record.spent_at)
        event = event_values(record, earning=earning, synthetic=worker.is_synthetic, legacy=False)
        event["recorded_via"] = recorded_via
        events.append(event)
        links.append(projection_values(event, record.id))

    db.execute(CanonicalTransaction.__table__.insert(), events)
    db.add_all(records)
    db.flush()
    db.execute(LedgerProjection.__table__.insert(), links)
    return [event["id"] for event in events]


def void_record(db: Session, record: Earning | Expense) -> None:
    """A legacy DELETE removes the projection and retains the canonical history."""
    from app.services.reconciliation import require_unallocated, serialize

    serialize(db, record.worker_id)
    target = LedgerProjection.earning_id if isinstance(record, Earning) else LedgerProjection.expense_id
    transaction_id = db.scalar(select(LedgerProjection.transaction_id).where(
        LedgerProjection.worker_id == record.worker_id, target == record.id,
    ))
    require_unallocated(db, record.worker_id, transaction_id)
    changed = db.execute(update(CanonicalTransaction).where(
        CanonicalTransaction.worker_id == record.worker_id,
        CanonicalTransaction.id == transaction_id,
        CanonicalTransaction.status == "posted",
    ).values(status="voided", voided_at=utcnow()))
    if changed.rowcount != 1:
        raise HTTPException(409, "Missing or inactive ledger projection")
    db.execute(delete(LedgerProjection).where(
        LedgerProjection.worker_id == record.worker_id, target == record.id,
    ))
    record_audit_event(
        db, worker_id=record.worker_id, actor_type="worker", event_type="transaction_voided",
        resource_type="transaction", resource_id=str(transaction_id),
        event_metadata={"projection_id": str(record.id), "schema_version": 1},
    )
    db.delete(record)
