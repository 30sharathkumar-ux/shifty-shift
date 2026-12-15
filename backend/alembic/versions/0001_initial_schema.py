"""Initial ShiftShield database schema (Section 12 blueprint).

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0001_initial"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "workers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("name", sa.String(length=120), nullable=True),
        sa.Column("external_auth_id", sa.String(length=120), nullable=False, unique=True),
        sa.Column("preferred_language", sa.String(length=32), nullable=False, server_default="en"),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_workers_external_auth_id", "workers", ["external_auth_id"])

    op.create_table(
        "worker_categories",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("worker_id", "category", name="uq_worker_category"),
    )
    op.create_index("ix_worker_categories_worker_id", "worker_categories", ["worker_id"])

    op.create_table(
        "income_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_name", sa.String(length=120), nullable=False),
        sa.Column("work_category", sa.String(length=40), nullable=False),
        sa.Column("connection_type", sa.String(length=32), nullable=False),
        sa.Column("connection_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_income_sources_worker_id", "income_sources", ["worker_id"])
    op.create_index("ix_income_sources_worker_name", "income_sources", ["worker_id", "source_name"])

    op.create_table(
        "earnings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", sa.Uuid(), sa.ForeignKey("income_sources.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("gross_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("incentive_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tip_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("deduction_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("earned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payout_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reference_id", sa.String(length=120), nullable=True),
        sa.Column("verification_status", sa.String(length=32), nullable=False),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("notes", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("worker_id", "source_id", "reference_id", name="uq_earnings_worker_source_ref"),
    )
    op.create_index("ix_earnings_worker_id", "earnings", ["worker_id"])
    op.create_index("ix_earnings_source_id", "earnings", ["source_id"])
    op.create_index("ix_earnings_worker_earned_at", "earnings", ["worker_id", "earned_at"])

    op.create_table(
        "expenses",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("expense_type", sa.String(length=32), nullable=False),
        sa.Column("spent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column("data_provenance", sa.String(length=32), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_expenses_worker_id", "expenses", ["worker_id"])
    op.create_index("ix_expenses_worker_spent_at", "expenses", ["worker_id", "spent_at"])
    op.create_index("ix_expenses_worker_type", "expenses", ["worker_id", "expense_type"])

    op.create_table(
        "obligations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=120), nullable=False),
        sa.Column("category", sa.String(length=40), nullable=False),
        sa.Column("amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=False),
        sa.Column("frequency", sa.String(length=24), nullable=False),
        sa.Column("is_essential", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_obligations_worker_id", "obligations", ["worker_id"])
    op.create_index("ix_obligations_worker_due_date", "obligations", ["worker_id", "due_date"])

    op.create_table(
        "savings_goals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("goal_name", sa.String(length=120), nullable=False),
        sa.Column("target_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("current_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_savings_goals_worker_id", "savings_goals", ["worker_id"])

    op.create_table(
        "financial_alerts",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("alert_type", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=24), nullable=False),
        sa.Column("baseline_period", sa.String(length=64), nullable=False),
        sa.Column("comparison_period", sa.String(length=64), nullable=False),
        sa.Column("baseline_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("recent_value", sa.Numeric(14, 2), nullable=False),
        sa.Column("percentage_change", sa.Numeric(7, 2), nullable=False),
        sa.Column("evidence_json", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_financial_alerts_worker_id", "financial_alerts", ["worker_id"])

    op.create_table(
        "scenario_runs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("scenario_type", sa.String(length=48), nullable=False),
        sa.Column("input_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("assumptions_json", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_scenario_runs_worker_id", "scenario_runs", ["worker_id"])

    op.create_table(
        "consent_records",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("data_source", sa.String(length=120), nullable=False),
        sa.Column("purpose", sa.String(length=255), nullable=False),
        sa.Column("data_categories", sa.JSON(), nullable=False),
        sa.Column("consent_status", sa.String(length=24), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_consent_records_worker_id", "consent_records", ["worker_id"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("worker_id", sa.Uuid(), sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_type", sa.String(length=32), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=48), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=True),
        sa.Column("event_metadata", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_worker_id", "audit_events", ["worker_id"])
    op.create_index("ix_audit_events_worker_created", "audit_events", ["worker_id", "created_at"])


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("consent_records")
    op.drop_table("scenario_runs")
    op.drop_table("financial_alerts")
    op.drop_table("savings_goals")
    op.drop_table("obligations")
    op.drop_table("expenses")
    op.drop_table("earnings")
    op.drop_table("income_sources")
    op.drop_table("worker_categories")
    op.drop_table("workers")
