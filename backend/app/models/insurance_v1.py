"""Frozen Phase 19 insurance coverage inventory and claim tracking contract."""

import sqlalchemy as sa

from app.models.ledger_v1 import owned_fk, scoped_id


def define_insurance(metadata):
    policies = sa.Table(
        "insurance_policies",
        metadata,
        *scoped_id(),
        sa.Column("provider_name", sa.String(80), nullable=False),
        sa.Column("policy_kind", sa.String(32), nullable=False),
        sa.Column("policy_number_masked", sa.String(40), nullable=False),
        sa.Column("terms_reference", sa.String(255), nullable=False),
        sa.Column("official_contact", sa.String(120), nullable=False),
        sa.Column("effective_from", sa.Date, nullable=False),
        sa.Column("effective_to", sa.Date, nullable=False),
        sa.Column("coverage_amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("eligibility_note", sa.Text, nullable=False),
        sa.Column("exclusions_reference", sa.Text, nullable=False),
        sa.Column("source_status", sa.String(32), nullable=False),
        sa.Column("duplicate_group_key", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("effective_from <= effective_to"),
        sa.CheckConstraint("coverage_amount > 0"),
        sa.CheckConstraint(
            "policy_kind IN ('platform_employer','government_scheme','authorized_partner')"
        ),
        sa.CheckConstraint(
            "source_status IN ('verified_partner','self_reported','unverified_benefit')"
        ),
        sa.Index("ix_insurance_policies_worker_dates", "worker_id", "effective_to", "id"),
    )
    claims = sa.Table(
        "insurance_claims",
        metadata,
        *scoped_id(),
        sa.Column("policy_id", sa.Uuid, nullable=False),
        sa.Column("idempotency_key", sa.String(80), nullable=False),
        sa.Column("incident_date", sa.Date, nullable=False),
        sa.Column("claim_type", sa.String(48), nullable=False),
        sa.Column("claimed_amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("checklist_json", sa.JSON, nullable=False),
        sa.Column("evidence_ids_json", sa.JSON, nullable=False),
        sa.Column("partner_submission_consented", sa.Boolean, nullable=False),
        sa.Column("grievance_ticket_id", sa.String(64)),
        sa.Column("provider_mode", sa.String(32), nullable=False),
        sa.Column("disclaimer", sa.Text, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        owned_fk("policy_id", "insurance_policies"),
        sa.UniqueConstraint("worker_id", "idempotency_key"),
        sa.CheckConstraint("claimed_amount > 0"),
        sa.CheckConstraint(
            "status IN ('draft','checklist_ready','sandbox_submitted','partner_review_disabled','escalated_grievance')"
        ),
        sa.Index("ix_insurance_claims_worker_created", "worker_id", "created_at", "id"),
    )
    return policies, claims


def migration_tables():
    metadata = sa.MetaData()
    sa.Table("workers", metadata, sa.Column("id", sa.Uuid))
    return define_insurance(metadata)
