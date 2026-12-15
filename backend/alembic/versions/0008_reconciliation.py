"""Many observations per posted transaction and ordered worker decisions."""
from alembic import op
import sqlalchemy as sa

from app.models.reconciliation_v1 import change_candidates, migration_metadata

revision = "0008_reconciliation"
down_revision = "0007_extractions"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    change_candidates(bind, upgrade=True)
    migration_metadata().tables["reconciliation_changes"].create(bind)


def downgrade():
    bind = op.get_bind()
    if bind.scalar(sa.text("SELECT count(*) FROM reconciliation_changes")):
        raise RuntimeError("Preserve reconciliation decisions and roll forward.")
    if bind.dialect.name == "sqlite" and not bind.connection.driver_connection.in_transaction:
        bind.exec_driver_sql("BEGIN IMMEDIATE")
    op.drop_table("reconciliation_changes")
    change_candidates(bind, upgrade=False)
