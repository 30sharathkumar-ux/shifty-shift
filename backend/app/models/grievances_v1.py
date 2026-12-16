"""Frozen Phase 21 persistent grievance case and evidence linkage contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import scoped_id


def define_grievances(metadata):
    return sa.Table(
        "grievance_cases",
        metadata,
        *scoped_id(),
        sa.Column("category", sa.String(48), nullable=False),
        sa.Column("subject", sa.String(160), nullable=False),
        sa.Column("responsible_institution", sa.String(120), nullable=False),
        sa.Column("linked_transaction_id", sa.Uuid),
        sa.Column("linked_settlement_id", sa.Uuid),
        sa.Column("linked_claim_id", sa.Uuid),
        sa.Column("evidence_ids_json", sa.JSON, nullable=False),
        sa.Column("status", sa.String(36), nullable=False),
        sa.Column("external_report_confirmed", sa.Boolean, nullable=False),
        sa.Column("authorized_channel", sa.String(120)),
        sa.Column("resolution_note", sa.Text),
        sa.Column("status_history_json", sa.JSON, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "category IN ('scam_report','unauthorized_debit','payout_delay','settlement_discrepancy','insurance_claim','other')"
        ),
        sa.CheckConstraint(
            "status IN ('draft','open_under_review','awaiting_institution','external_escalation_confirmed','verified_resolved')"
        ),
        sa.Index("ix_grievance_cases_worker_created", "worker_id", "created_at", "id"),
    )


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    return (define_grievances(metadata),)
