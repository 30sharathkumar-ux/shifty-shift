"""Frozen Phase 18 partner credit application contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import owned_fk, scoped_id


def define_partner_applications(metadata):
    return sa.Table(
        "partner_applications",
        metadata,
        *scoped_id(),
        sa.Column("product_type", sa.String(32), nullable=False),
        sa.Column("partner_name", sa.String(80), nullable=False),
        sa.Column("provider_mode", sa.String(32), nullable=False),
        sa.Column("consent_record_id", sa.Uuid),
        sa.Column("passport_id", sa.Uuid),
        sa.Column("requested_amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("disclosure_version", sa.String(32), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("partner_attribution_note", sa.Text, nullable=False),
        sa.Column("affordability_snapshot_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True)),
        owned_fk("consent_record_id", "consent_records"),
        owned_fk("passport_id", "income_passports"),
        sa.CheckConstraint("requested_amount > 0"),
        sa.CheckConstraint(
            "status IN ('sandbox_submitted','partner_review_disabled','withdrawn')"
        ),
        sa.Index("ix_partner_apps_worker_created", "worker_id", "created_at", "id"),
    )


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    sa.Table(
        "consent_records",
        metadata,
        sa.Column("worker_id", sa.Uuid),
        sa.Column("id", sa.Uuid),
    )
    sa.Table(
        "income_passports",
        metadata,
        sa.Column("worker_id", sa.Uuid),
        sa.Column("id", sa.Uuid),
    )
    return (define_partner_applications(metadata),)
