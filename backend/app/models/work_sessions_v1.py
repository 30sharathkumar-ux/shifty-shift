"""Frozen Phase 13 work-session and ledger attribution contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import define_tables, owned_fk, PARENT_KEYS, scoped_id


def define_work_sessions(metadata):
    sessions = sa.Table(
        "work_sessions", metadata, *scoped_id(),
        sa.Column("source_id", sa.Uuid, nullable=False),
        sa.Column("work_date", sa.Date, nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("ended_at", sa.DateTime(timezone=True)),
        sa.Column("distance_km", sa.Numeric(9, 3)),
        sa.Column("costs_reviewed", sa.Boolean, nullable=False),
        sa.Column("incentive_context", sa.String(16), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voided_at", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer, nullable=False),
        owned_fk("source_id", "income_sources"),
        sa.CheckConstraint("(started_at IS NULL AND ended_at IS NULL) OR "
                           "(started_at IS NOT NULL AND ended_at IS NOT NULL AND started_at < ended_at)"),
        sa.CheckConstraint("distance_km >= 0"),
        sa.CheckConstraint("incentive_context IN ('unknown','standard','time_limited','target_based','other')"),
        sa.CheckConstraint("version >= 1"),
        sa.Index("ix_work_sessions_worker_date", "worker_id", "work_date", "id"),
    )
    entries = sa.Table(
        "work_session_entries", metadata,
        sa.Column("worker_id", sa.Uuid, primary_key=True),
        sa.Column("transaction_id", sa.Uuid, primary_key=True),
        sa.Column("session_id", sa.Uuid, nullable=False),
        owned_fk("transaction_id", "canonical_transactions"),
        owned_fk("session_id", "work_sessions"),
        sa.Index("ix_work_entries_session", "worker_id", "session_id"),
    )
    return sessions, entries


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    for name, keys in PARENT_KEYS.items():
        sa.Table(name, metadata, *(sa.Column(key, sa.Uuid) for key in keys))
    define_tables(metadata)
    return define_work_sessions(metadata)
