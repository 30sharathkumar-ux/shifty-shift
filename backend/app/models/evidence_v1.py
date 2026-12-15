"""Frozen additive columns for revision 0009."""

import sqlalchemy as sa

from app.models.ledger_v1 import define_tables, PARENT_KEYS


def retention_columns(metadata):
    evidence = metadata.tables["financial_evidence"]
    evidence.append_column(sa.Column("redacted_at", sa.DateTime(timezone=True)))
    index = sa.Index("ix_evidence_retention", evidence.c.redacted_at, evidence.c.retain_until)
    metadata.tables["canonical_transactions"].append_column(sa.Column("recorded_via", sa.String(24)))
    return index


def upgrade_columns(bind):
    # Shared by Alembic and the unversioned local SQLite startup path.
    inspector = sa.inspect(bind)
    if "redacted_at" not in {column["name"] for column in inspector.get_columns("financial_evidence")}:
        timestamp = sa.DateTime(timezone=True).compile(dialect=bind.dialect)
        bind.exec_driver_sql(f"ALTER TABLE financial_evidence ADD COLUMN redacted_at {timestamp}")
    if "recorded_via" not in {column["name"] for column in inspector.get_columns("canonical_transactions")}:
        bind.exec_driver_sql("ALTER TABLE canonical_transactions ADD COLUMN recorded_via VARCHAR(24)")

    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    for name, keys in PARENT_KEYS.items():
        sa.Table(name, metadata, *(sa.Column(key, sa.Uuid) for key in keys))
    define_tables(metadata)
    retention_columns(metadata).create(bind, checkfirst=True)
