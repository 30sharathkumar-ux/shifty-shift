"""Frozen Phase 15 income and expense forecasting snapshot contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import scoped_id


def define_forecasts(metadata):
    return sa.Table(
        "forecast_runs",
        metadata,
        *scoped_id(),
        sa.Column("horizon_days", sa.Integer, nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("as_of_date", sa.Date, nullable=False),
        sa.Column("model_name", sa.String(48), nullable=False),
        sa.Column("model_version", sa.String(32), nullable=False),
        sa.Column("data_snapshot_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("sample_active_days", sa.Integer, nullable=False),
        sa.Column("sample_calendar_days", sa.Integer, nullable=False),
        sa.Column("result_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("horizon_days >= 1 AND horizon_days <= 60"),
        sa.CheckConstraint("sample_active_days >= 0 AND sample_calendar_days >= 0"),
        sa.CheckConstraint(
            "status IN ('ready','sparse_fallback','disabled_inadequate_quality')"
        ),
        sa.Index("ix_forecast_runs_worker_created", "worker_id", "created_at", "id"),
    )


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    return (define_forecasts(metadata),)
