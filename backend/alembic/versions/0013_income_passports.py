"""Add worker-controlled income passports (Phase 17)."""

from alembic import op
import sqlalchemy as sa

from app.models.passports_v1 import migration_tables

revision = "0013_income_passports"
down_revision = "0012_forecasts"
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
    if bind.scalar(sa.text("SELECT count(*) FROM income_passports")):
        raise RuntimeError("Preserve worker income passport records and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("income_passports")
