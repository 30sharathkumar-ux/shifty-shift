"""Immutable extraction snapshot and one terminal worker decision per candidate."""
import sqlalchemy as sa


def define_extractions(metadata):
    return sa.Table(
        "candidate_extractions", metadata,
        sa.Column("candidate_id", sa.Uuid, primary_key=True),
        sa.Column("worker_id", sa.Uuid, nullable=False),
        sa.ForeignKeyConstraint(
            ["worker_id", "candidate_id"],
            ["transaction_candidates.worker_id", "transaction_candidates.id"], ondelete="CASCADE",
        ),
        sa.Column("snapshot", sa.JSON, nullable=False),
        sa.Column("corrected_label", sa.String(32)),
        sa.Column("corrected_at", sa.DateTime(timezone=True)),
        sa.Column("allow_evaluation", sa.Boolean, nullable=False, default=False),
        sa.CheckConstraint("(corrected_label IS NULL AND corrected_at IS NULL AND NOT allow_evaluation)"
                           " OR (corrected_label IS NOT NULL AND corrected_at IS NOT NULL)"),
    )
