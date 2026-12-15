"""Add scoped ledger tables and backfill existing confirmed earnings and expenses."""

from alembic import op
import sqlalchemy as sa

from app.models.ledger_backfill_v1 import backfill, create_parent_indexes
from app.models.ledger_v1 import PARENT_KEYS, define_tables

revision = "0004_canonical_ledger"
down_revision = "0003_worker_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    # pysqlite otherwise delays BEGIN until the first INSERT, after DDL.
    if bind.dialect.name == "sqlite" and not bind.connection.driver_connection.in_transaction:
        bind.exec_driver_sql("BEGIN")
    metadata = sa.MetaData()
    for name in ("workers", *PARENT_KEYS):
        table = sa.Table(name, metadata, autoload_with=bind, resolve_fks=False)
        # SQLite reflection sees CHAR(32) for UUID columns.
        for column in ("id", "worker_id", "source_id"):
            if column in table.c:
                table.c[column].type = sa.Uuid()
    parents = set(metadata.tables)
    define_tables(metadata)
    create_parent_indexes(bind, metadata)
    ledger = [table for name, table in metadata.tables.items() if name not in parents]
    metadata.create_all(bind, tables=ledger, checkfirst=False)
    backfill(bind, metadata)


def downgrade() -> None:
    # Legacy projections cannot reconstruct reviews, voids or operation receipts.
    raise RuntimeError("Forward-only ledger migration. Restore the pre-upgrade backup or roll forward.")
