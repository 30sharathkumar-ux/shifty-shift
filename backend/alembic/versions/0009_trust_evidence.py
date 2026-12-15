"""Record import channel and support irreversible removal of evidence details."""

from alembic import op
import sqlalchemy as sa

from app.models.evidence_v1 import upgrade_columns

revision = "0009_trust_evidence"
down_revision = "0008_reconciliation"
branch_labels = None
depends_on = None


def upgrade():
    if op.get_bind().dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    upgrade_columns(op.get_bind())


def downgrade():
    bind = op.get_bind()
    if bind.scalar(sa.text("SELECT count(*) FROM financial_evidence WHERE redacted_at IS NOT NULL")):
        raise RuntimeError("Preserve evidence deletion history and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_index("ix_evidence_retention", table_name="financial_evidence")
    op.drop_column("financial_evidence", "redacted_at")
    op.drop_column("canonical_transactions", "recorded_via")
