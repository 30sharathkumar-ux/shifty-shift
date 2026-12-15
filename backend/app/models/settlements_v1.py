"""Frozen Phase 12 relational contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import define_tables, owned_fk, PARENT_KEYS, scoped_id


def define_settlements(metadata):
    settlements = sa.Table(
        "platform_settlements", metadata, *scoped_id(),
        sa.Column("earning_id", sa.Uuid, nullable=False),
        sa.Column("source_id", sa.Uuid, nullable=False),
        sa.Column("original_due_date", sa.Date, nullable=False),
        sa.Column("due_date", sa.Date, nullable=False),
        sa.Column("original_expected", sa.Numeric(15, 2), nullable=False),
        sa.Column("expected", sa.Numeric(15, 2), nullable=False),
        sa.Column("expected_candidate_id", sa.Uuid),
        sa.Column("adjustment_candidate_id", sa.Uuid),
        sa.Column("grievance_id", sa.String(64)),
        sa.Column("version", sa.Integer, nullable=False),
        sa.Column("adjusted", sa.Boolean, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["worker_id", "earning_id", "source_id"],
            ["canonical_transactions.worker_id", "canonical_transactions.id", "canonical_transactions.source_id"],
        ),
        owned_fk("expected_candidate_id", "transaction_candidates"),
        owned_fk("adjustment_candidate_id", "transaction_candidates"),
        sa.UniqueConstraint("worker_id", "earning_id"),
        sa.UniqueConstraint("worker_id", "adjustment_candidate_id"),
        sa.CheckConstraint("original_expected > 0 AND expected >= 0 AND version > 0"),
        sa.Index("ix_settlements_worker_due", "worker_id", "due_date", "id"),
    )
    reversals = sa.Table(
        "settlement_reversals", metadata,
        sa.Column("worker_id", sa.Uuid, primary_key=True),
        sa.Column("settlement_id", sa.Uuid, primary_key=True),
        sa.Column("transaction_id", sa.Uuid, primary_key=True),
        sa.Column("amount", sa.Numeric(15, 2), nullable=False),
        owned_fk("settlement_id", "platform_settlements"),
        owned_fk("transaction_id", "canonical_transactions"),
        sa.CheckConstraint("amount > 0"),
        sa.Index("ix_settlement_reversals_worker_tx", "worker_id", "transaction_id"),
    )
    return settlements, reversals


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    for name, keys in PARENT_KEYS.items():
        sa.Table(name, metadata, *(sa.Column(key, sa.Uuid) for key in keys))
    define_tables(metadata)
    return define_settlements(metadata)
