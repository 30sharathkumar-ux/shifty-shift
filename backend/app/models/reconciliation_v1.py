"""Frozen revision 0008. Candidate ownership and all v1 posting checks remain."""
import sqlalchemy as sa

from app.models.extraction_v1 import define_extractions
from app.models.ledger_v1 import define_tables, owned_fk, PARENT_KEYS


def allow_multiple_observations(table):
    constraint, = (c for c in table.constraints if isinstance(c, sa.UniqueConstraint)
                   and list(c.columns.keys()) == ["worker_id", "transaction_id"])
    table.constraints.remove(constraint)
    return (
        sa.Index("ix_match_block", table.c.worker_id, table.c.review_state, table.c.currency,
                 table.c.direction, table.c.amount, table.c.occurred_at),
        sa.Index("ix_match_reference", table.c.worker_id, table.c.reference),
    )


def define_changes(metadata):
    return sa.Table(
        "reconciliation_changes", metadata,
        sa.Column("worker_id", sa.Uuid, sa.ForeignKey("workers.id"), primary_key=True),
        sa.Column("revision", sa.Integer, primary_key=True),
        sa.Column("action", sa.String(16), nullable=False),
        sa.Column("candidate_id", sa.Uuid),
        sa.Column("previous_id", sa.Uuid),
        sa.Column("transaction_id", sa.Uuid, nullable=False),
        sa.Column("amount", sa.Numeric(15, 2)),
        sa.Column("explanation", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        owned_fk("candidate_id", "transaction_candidates"),
        owned_fk("previous_id", "canonical_transactions"),
        owned_fk("transaction_id", "canonical_transactions"),
        sa.CheckConstraint("revision > 0"),
        sa.CheckConstraint("action IN ('confirm','exact','link','separate','merge','split','relink','correct','allocate')"),
        sa.CheckConstraint(
            "(action = 'allocate' AND candidate_id IS NULL AND previous_id IS NOT NULL "
            "AND previous_id <> transaction_id AND amount IS NOT NULL AND amount >= 0) OR "
            "(action <> 'allocate' AND candidate_id IS NOT NULL AND amount IS NULL)"
        ),
        sa.Index("ix_reconciliation_pair", "worker_id", "action", "previous_id", "transaction_id", "revision"),
    )


def migration_metadata():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    for name, keys in PARENT_KEYS.items():
        sa.Table(name, metadata, *(sa.Column(key, sa.Uuid) for key in keys))
    define_tables(metadata)
    define_extractions(metadata)
    define_changes(metadata)
    return metadata


def change_candidates(bind, *, upgrade):
    metadata = migration_metadata()
    candidates = metadata.tables["transaction_candidates"]
    if upgrade:
        indexes = allow_multiple_observations(candidates)
    if bind.dialect.name == "sqlite":
        # SQLite cannot drop an implicit unique index. Stage both tables before
        # rebuilding the parent, including the ON DELETE CASCADE child.
        if not bind.connection.driver_connection.in_transaction:
            bind.exec_driver_sql("BEGIN IMMEDIATE")
        tables = [candidates]
        if sa.inspect(bind).has_table("candidate_extractions"):
            tables.append(metadata.tables["candidate_extractions"])
        for table in reversed(tables):
            bind.exec_driver_sql(f"CREATE TEMP TABLE saved_{table.name} AS SELECT * FROM {table.name}")
            table.drop(bind)
        for table in tables:
            table.create(bind)
            columns = ", ".join(table.c.keys())
            bind.exec_driver_sql(f"INSERT INTO {table.name} ({columns}) SELECT {columns} FROM saved_{table.name}")
            bind.exec_driver_sql(f"DROP TABLE saved_{table.name}")
        if bind.exec_driver_sql("PRAGMA foreign_key_check").first():
            raise RuntimeError("Invalid ownership after rebuilding candidate tables")
    elif upgrade:
        unique, = [item for item in sa.inspect(bind).get_unique_constraints(candidates.name)
                   if item["column_names"] == ["worker_id", "transaction_id"]]
        name = bind.dialect.identifier_preparer.quote(unique["name"])
        bind.exec_driver_sql(f"ALTER TABLE transaction_candidates DROP CONSTRAINT {name}")
        for index in indexes:
            index.create(bind)
    else:
        bind.exec_driver_sql("DROP INDEX ix_match_block")
        bind.exec_driver_sql("DROP INDEX ix_match_reference")
        bind.exec_driver_sql("ALTER TABLE transaction_candidates ADD UNIQUE (worker_id, transaction_id)")
