"""Frozen Phase 17 worker-controlled income passport contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import scoped_id


def define_passports(metadata):
    return sa.Table(
        "income_passports",
        metadata,
        *scoped_id(),
        sa.Column("period_start", sa.Date, nullable=False),
        sa.Column("period_end", sa.Date, nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("purpose", sa.String(160), nullable=False),
        sa.Column("recipient_label", sa.String(120)),
        sa.Column("share_token_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("is_synthetic", sa.Boolean, nullable=False),
        sa.Column("reviewed_by_worker", sa.Boolean, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("snapshot_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("period_start <= period_end"),
        sa.Index("ix_income_passports_worker_created", "worker_id", "created_at", "id"),
    )


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    return (define_passports(metadata),)
