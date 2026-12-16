"""Add insurance coverage inventory and idempotent claim drafts (Phase 19)."""

from alembic import op
import sqlalchemy as sa

from app.models.insurance_v1 import migration_tables

revision = "0015_insurance_claims"
down_revision = "0014_partner_applications"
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
    if bind.scalar(sa.text("SELECT count(*) FROM insurance_claims")) or bind.scalar(
        sa.text("SELECT count(*) FROM insurance_policies")
    ):
        raise RuntimeError("Preserve insurance policies and claims records and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("insurance_claims")
    op.drop_table("insurance_policies")
