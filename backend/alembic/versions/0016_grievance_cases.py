"""Add persistent grievance cases with evidence linkage (Phase 21)."""

from alembic import op
import sqlalchemy as sa

from app.models.grievances_v1 import migration_tables

revision = "0016_grievance_cases"
down_revision = "0015_insurance_claims"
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
    if bind.scalar(sa.text("SELECT count(*) FROM grievance_cases")):
        raise RuntimeError("Preserve persistent grievance cases and roll forward.")
    if bind.dialect.name == "sqlite":
        op.execute("BEGIN IMMEDIATE")
    op.drop_table("grievance_cases")
