"""Add persisted income and expense forecast runs (Phase 15)."""

from alembic import op
import sqlalchemy as sa

from app.models.forecasts_v1 import migration_tables

revision = "0012_forecasts"
down_revision = "0011_work_sessions"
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
    if bind.scalar(sa.text("SELECT count(*) FROM forecast_runs")):
        raise RuntimeError("Preserve forecast run snapshots and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("forecast_runs")
