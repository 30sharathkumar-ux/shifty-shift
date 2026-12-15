"""Add worker alert preference columns.

Revision ID: 0002_worker_prefs
Revises: 0001_initial
Create Date: 2026-12-13
"""
from decimal import Decimal
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002_worker_prefs"
down_revision: Union[str, Sequence[str], None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "workers",
        sa.Column(
            "shock_drop_threshold_pct",
            sa.Numeric(precision=7, scale=2),
            nullable=False,
            server_default=str(Decimal("25.00")),
        ),
    )
    op.add_column(
        "workers",
        sa.Column(
            "obligation_horizon_days",
            sa.Integer(),
            nullable=False,
            server_default="14",
        ),
    )


def downgrade() -> None:
    op.drop_column("workers", "obligation_horizon_days")
    op.drop_column("workers", "shock_drop_threshold_pct")
