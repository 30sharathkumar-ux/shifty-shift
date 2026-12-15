"""Single-use Gmail OAuth attempts."""
import sqlalchemy as sa


def define_attempts(metadata):
    return sa.Table(
        "gmail_oauth_attempts", metadata,
        sa.Column("state_hash", sa.String(64), primary_key=True),
        sa.Column("worker_id", sa.Uuid, sa.ForeignKey("workers.id"), nullable=False),
        sa.Column("session_id", sa.Uuid, sa.ForeignKey("worker_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("browser_hash", sa.String(64), nullable=False),
        sa.Column("verifier", sa.LargeBinary, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, index=True),
    )
