"""Frozen Phase 26 tables: durable scheduler leases, worker notification prefs & log."""

import sqlalchemy as sa


def define_scheduler_leases(metadata: sa.MetaData) -> sa.Table:
    return sa.Table(
        "scheduler_leases",
        metadata,
        sa.Column("job_name", sa.String(64), primary_key=True),
        sa.Column("owner_id", sa.String(80), nullable=False),
        sa.Column("lease_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_run_at", sa.DateTime(timezone=True)),
        sa.Column("last_status", sa.String(24), nullable=False, server_default="idle"),
        sa.Column("run_count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(400)),
    )


def define_notification_preferences(metadata: sa.MetaData) -> sa.Table:
    return sa.Table(
        "notification_preferences",
        metadata,
        sa.Column("worker_id", sa.Uuid, primary_key=True),
        sa.Column("opted_out", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("quiet_hours_start", sa.Integer, nullable=False, server_default="22"),
        sa.Column("quiet_hours_end", sa.Integer, nullable=False, server_default="7"),
        sa.Column("categories_json", sa.JSON, nullable=False),
        sa.Column("channel", sa.String(16), nullable=False, server_default="in_app"),
        sa.Column("daily_limit", sa.Integer, nullable=False, server_default="2"),
        sa.Column("include_amounts_on_lock_screen", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.CheckConstraint("channel IN ('in_app','push','none')"),
        sa.CheckConstraint("quiet_hours_start BETWEEN 0 AND 23"),
        sa.CheckConstraint("quiet_hours_end BETWEEN 0 AND 23"),
        sa.CheckConstraint("daily_limit BETWEEN 0 AND 10"),
    )


def define_worker_notifications(metadata: sa.MetaData) -> sa.Table:
    return sa.Table(
        "worker_notifications",
        metadata,
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("worker_id", sa.Uuid, nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("idempotency_key", sa.String(96), nullable=False),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body_preview", sa.String(280), nullable=False),
        sa.Column("channel", sa.String(16), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False, server_default="1"),
        sa.Column("scheduled_for", sa.Date, nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["worker_id"], ["workers.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("worker_id", "idempotency_key"),
        sa.CheckConstraint("status IN ('queued','delivered','suppressed','failed')"),
        sa.Index("ix_worker_notif_due", "worker_id", "scheduled_for", "status"),
    )


def migration_tables() -> list[sa.Table]:
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid, primary_key=True))
    return [
        define_scheduler_leases(metadata),
        define_notification_preferences(metadata),
        define_worker_notifications(metadata),
    ]
