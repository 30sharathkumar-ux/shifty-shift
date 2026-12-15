"""Frozen queue schema for migration 0005."""
import sqlalchemy as sa


def define_jobs(metadata):
    return sa.Table(
        "ingestion_jobs", metadata,
        sa.Column("id", sa.Uuid, primary_key=True),
        sa.Column("worker_id", sa.Uuid, nullable=False),
        sa.Column("connection_id", sa.Uuid, nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("cursor", sa.String(512)),
        sa.Column("payload", sa.JSON, nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("attempts", sa.Integer, nullable=False),
        sa.Column("available_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_id", sa.Uuid),
        sa.Column("lease_until", sa.DateTime(timezone=True)),
        sa.Column("error_category", sa.String(40)),
        sa.Column("processed", sa.Integer, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.ForeignKeyConstraint(["worker_id", "connection_id"],
                                ["data_connections.worker_id", "data_connections.id"]),
        sa.UniqueConstraint("worker_id", "key_hash"),
        sa.CheckConstraint("kind IN ('sync','message','csv','document')"),
        sa.CheckConstraint("attempts BETWEEN 0 AND 3 AND processed >= 0"),
        sa.CheckConstraint(
            "(status = 'running' AND lease_id IS NOT NULL AND lease_until IS NOT NULL) OR "
            "(status IN ('queued','retry','succeeded','dead_letter','cancelled') "
            "AND lease_id IS NULL AND lease_until IS NULL)"
        ),
        sa.Index("ix_ingestion_due", "status", "available_at"),
        sa.Index("ix_ingestion_owner", "worker_id", "connection_id", "created_at"),
    )
