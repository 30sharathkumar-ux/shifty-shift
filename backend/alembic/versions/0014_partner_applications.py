"""Add sandbox partner credit readiness applications (Phase 18)."""

from alembic import op
import sqlalchemy as sa

from app.models.partner_applications_v1 import migration_tables

revision = "0014_partner_applications"
down_revision = "0013_income_passports"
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
    if bind.scalar(sa.text("SELECT count(*) FROM partner_applications")):
        raise RuntimeError("Preserve partner application records and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("partner_applications")
