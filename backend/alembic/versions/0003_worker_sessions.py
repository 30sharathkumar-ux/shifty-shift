"""Bind verified provider subjects and persist revocable sessions."""

from alembic import op
import sqlalchemy as sa

revision = "0003_worker_sessions"
down_revision = "0002_worker_prefs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "worker_identities",
        sa.Column("issuer", sa.String(264), primary_key=True),
        sa.Column("subject", sa.String(255), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"),
                  nullable=False, unique=True),
    )
    op.create_table(
        "worker_sessions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"),
                  nullable=False),
        sa.Column("issued_at", sa.BigInteger(), nullable=False),
        sa.Column("expires_at", sa.BigInteger(), nullable=False),
        sa.Column("revoked_at", sa.BigInteger()),
        sa.Column("provider_digest", sa.String(64), unique=True),
        sa.Column("retain_until", sa.BigInteger(), nullable=False),
    )
    op.create_index("ix_worker_sessions_worker_id", "worker_sessions", ["worker_id"])
    op.create_index("ix_worker_sessions_retain_until", "worker_sessions", ["retain_until"])


def downgrade() -> None:
    op.drop_table("worker_sessions")
    op.drop_table("worker_identities")
