"""Add durable one-time OAuth attempts for the Gmail test connector."""
import sqlalchemy as sa
from alembic import op

from app.models.gmail_v1 import define_attempts

revision = "0006_gmail_oauth"
down_revision = "0005_ingestion_jobs"
branch_labels = None
depends_on = None


def upgrade():
    metadata = sa.MetaData()
    for name in ("workers", "worker_sessions"):
        sa.Table(name, metadata, sa.Column("id", sa.Uuid))
    define_attempts(metadata).create(op.get_bind())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM data_connections WHERE provider = 'gmail'")):
        raise RuntimeError("Preserve Gmail connection history and roll forward.")
    op.drop_table("gmail_oauth_attempts")
