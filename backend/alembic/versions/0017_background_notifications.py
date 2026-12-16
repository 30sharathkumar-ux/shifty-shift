"""Add durable scheduler leases, notification preferences & idempotent notification log (Phase 26)."""

from alembic import op
import sqlalchemy as sa

from app.models.notifications_v1 import migration_tables

revision = "0017_background_notifications"
down_revision = "0016_grievance_cases"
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
    if bind.scalar(sa.text("SELECT count(*) FROM worker_notifications")):
        raise RuntimeError("Preserve notification audit history and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("worker_notifications")
    op.drop_table("notification_preferences")
    op.drop_table("scheduler_leases")
