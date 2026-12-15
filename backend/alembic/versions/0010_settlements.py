"""Persist settlement terms and worker-reviewed reversal allocations."""

from alembic import op
import sqlalchemy as sa

from app.models.settlements_v1 import migration_tables

revision = "0010_settlements"
down_revision = "0009_trust_evidence"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    for table in migration_tables():
        table.create(bind)


def downgrade():
    bind = op.get_bind()
    if bind.scalar(sa.text("SELECT count(*) FROM platform_settlements")):
        raise RuntimeError("Preserve settlement decisions and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("settlement_reversals")
    op.drop_table("platform_settlements")
