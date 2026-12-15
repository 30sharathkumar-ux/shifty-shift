"""Add scoped extraction evidence without reclassifying historical rows."""
import sqlalchemy as sa
from alembic import op

from app.models.extraction_v1 import define_extractions

revision = "0007_extractions"
down_revision = "0006_gmail_oauth"
branch_labels = None
depends_on = None


def upgrade():
    metadata = sa.MetaData()
    sa.Table("transaction_candidates", metadata, sa.Column("worker_id", sa.Uuid), sa.Column("id", sa.Uuid))
    define_extractions(metadata).create(op.get_bind())


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM candidate_extractions")):
        raise RuntimeError("Preserve extraction and review history and roll forward.")
    op.drop_table("candidate_extractions")
