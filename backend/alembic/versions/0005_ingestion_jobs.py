"""Persist bounded, worker-scoped inbox work."""

from alembic import op
import sqlalchemy as sa

from app.models.jobs_v1 import define_jobs

revision = "0005_ingestion_jobs"
down_revision = "0004_canonical_ledger"
branch_labels = None
depends_on = None


def upgrade():
    metadata = sa.MetaData()
    sa.Table("data_connections", metadata, sa.Column("worker_id", sa.Uuid), sa.Column("id", sa.Uuid))
    define_jobs(metadata).create(op.get_bind())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM ingestion_jobs")):
        raise RuntimeError("Preserve job history. Restore a pre-upgrade snapshot or roll forward.")
    op.drop_table("ingestion_jobs")
