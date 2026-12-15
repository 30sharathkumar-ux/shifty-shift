"""Frozen v1 mapping for revision 0004 and pre-Alembic SQLite demo stores."""

from datetime import datetime, timezone
from decimal import Decimal
import uuid
from zoneinfo import ZoneInfo

import sqlalchemy as sa

from app.models.ledger_v1 import PARENT_KEYS

KOLKATA = ZoneInfo("Asia/Kolkata")
ZERO = Decimal("0.00")


def utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def event_values(row, *, earning: bool, synthetic: bool, legacy: bool) -> dict:
    """Map one typed legacy record without inferring receipts or merging amounts."""
    kind = "earning" if earning else "expense"
    operation_key = f"{kind}:{row.id}"
    occurred = utc(row.earned_at if earning else row.spent_at)
    return dict(
        id=uuid.uuid5(row.worker_id, operation_key),
        worker_id=row.worker_id,
        operation_key=operation_key,
        economic_type=kind,
        direction="credit" if earning else "debit",
        amount=row.gross_amount + row.incentive_amount + row.tip_amount if earning else row.amount,
        incentive_amount=row.incentive_amount if earning else ZERO,
        tip_amount=row.tip_amount if earning else ZERO,
        deduction_amount=row.deduction_amount if earning else ZERO,
        currency=row.currency,
        occurred_at=occurred,
        effective_date=occurred.astimezone(KOLKATA).date(),
        payout_at=utc(row.payout_at) if earning and row.payout_at else None,
        received_at=None,
        created_at=utc(row.created_at),
        mode="synthetic" if synthetic else "sandbox",
        source_id=row.source_id if earning else None,
        category=None if earning else row.category,
        expense_type=None if earning else row.expense_type,
        provenance=row.data_provenance,
        verification_status=row.verification_status if earning else (
            "imported" if row.source == "imported" else "manual"
        ),
        review_state="legacy" if legacy else "confirmed",
        status="posted",
    )


def projection_values(event: dict, record_id: uuid.UUID) -> dict:
    earning = event["economic_type"] == "earning"
    return dict(
        worker_id=event["worker_id"],
        transaction_id=event["id"],
        economic_type=event["economic_type"],
        source_id=event["source_id"],
        earning_id=record_id if earning else None,
        expense_id=None if earning else record_id,
    )


def create_parent_indexes(bind: sa.Connection, metadata: sa.MetaData) -> None:
    for name in PARENT_KEYS:
        for index in metadata.tables[name].indexes:
            if index.name == f"uq_{name}_ledger_owner":
                index.create(bind, checkfirst=True)


def backfill(bind: sa.Connection, metadata: sa.MetaData) -> None:
    """Copy in bounded batches. Stop the upgrade on any unmappable legacy row."""
    tables = metadata.tables
    workers = tables["workers"]
    sources = tables["income_sources"]
    events = tables["canonical_transactions"]
    links = tables["ledger_projections"]
    for name, target in (("earnings", links.c.earning_id), ("expenses", links.c.expense_id)):
        records = tables[name]
        earning = name == "earnings"
        query = (
            sa.select(records, workers.c.is_synthetic)
            .select_from(records)
            .outerjoin(workers, workers.c.id == records.c.worker_id)
            .outerjoin(links, target == records.c.id)
            .where(target.is_(None))
        )
        if earning:
            query = query.outerjoin(sources, sa.and_(
                sources.c.id == records.c.source_id,
                sources.c.worker_id == records.c.worker_id,
            )).add_columns(sources.c.id.label("owned_source"))
        for rows in bind.execute(query).partitions(500):
            batch, projections = [], []
            for row in rows:
                if row.is_synthetic is None or (earning and row.owned_source is None):
                    raise RuntimeError(f"Invalid legacy {name} ownership. Repair before upgrade.")
                event = event_values(row, earning=earning, synthetic=row.is_synthetic, legacy=True)
                batch.append(event)
                projections.append(projection_values(event, row.id))
            bind.execute(events.insert(), batch)
            bind.execute(links.insert(), projections)
        remaining = bind.scalar(sa.select(sa.func.count()).select_from(query.subquery()))
        if remaining:
            raise RuntimeError(f"Incomplete {name} backfill")
