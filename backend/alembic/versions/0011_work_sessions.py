"""Add confirmed work sessions and unique ledger attribution."""

from alembic import op
import sqlalchemy as sa

from app.models.work_sessions_v1 import migration_tables

revision = "0011_work_sessions"
down_revision = "0010_settlements"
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
    if bind.scalar(sa.text("SELECT count(*) FROM work_sessions")):
        raise RuntimeError("Preserve confirmed work-session history and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("work_session_entries")
    op.drop_table("work_sessions")
