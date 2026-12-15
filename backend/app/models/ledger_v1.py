"""Frozen Phase 02 table definitions shared by ORM metadata and revision 0004.

Keep this version independent of application models. Future changes belong in
subsequent revisions. Existing parent tables are supplied by the caller.
"""

import sqlalchemy as sa


# SQLite requires exact unique keys on the referenced sides of composite FKs.
PARENT_KEYS = {
    "consent_records": ("worker_id", "id"),
    "income_sources": ("worker_id", "id"),
    "earnings": ("worker_id", "id", "source_id"),
    "expenses": ("worker_id", "id"),
}

KINDS = "'earning','expense','payout_receipt','transfer','refund','reversal','loan_proceeds','loan_repayment'"


def owned_fk(column: str, parent: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["worker_id", column], [f"{parent}.worker_id", f"{parent}.id"]
    )


def worker_column() -> sa.Column:
    return sa.Column("worker_id", sa.Uuid, sa.ForeignKey("workers.id", ondelete="CASCADE"), nullable=False)


def scoped_id() -> tuple:
    return (
        sa.Column("id", sa.Uuid, primary_key=True),
        worker_column(),
        sa.UniqueConstraint("worker_id", "id"),
    )


def financial_fields() -> tuple:
    return (
        sa.Column("economic_type", sa.String(24), nullable=False),
        sa.Column("direction", sa.String(6), nullable=False),
        sa.Column("amount", sa.Numeric(15, 2), nullable=False),
        sa.Column("currency", sa.String(8), nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("source_id", sa.Uuid),
        sa.Column("category", sa.String(64)),
        sa.Column("expense_type", sa.String(32)),
        owned_fk("source_id", "income_sources"),
        sa.CheckConstraint("amount > 0 AND direction IN ('credit','debit')"),
        sa.CheckConstraint(
            "(economic_type NOT IN ('loan_proceeds','payout_receipt') OR direction = 'credit') "
            "AND (economic_type <> 'loan_repayment' OR direction = 'debit')"
        ),
        sa.CheckConstraint(
            "(economic_type = 'earning' AND source_id IS NOT NULL AND direction = 'credit') OR "
            "(economic_type <> 'earning' AND source_id IS NULL)"
        ),
        sa.CheckConstraint(
            "(economic_type = 'expense' AND expense_type IS NOT NULL AND category IS NOT NULL "
            "AND direction = 'debit') OR (economic_type <> 'expense' AND expense_type IS NULL)"
        ),
    )


def define_tables(metadata: sa.MetaData) -> None:
    for name, columns in PARENT_KEYS.items():
        parent = metadata.tables[name]
        sa.Index(f"uq_{name}_ledger_owner", *(parent.c[key] for key in columns), unique=True)

    sa.Table(
        "data_connections", metadata, *scoped_id(),
        sa.Column("consent_id", sa.Uuid, nullable=False),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("scope", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("encrypted_credential_ref", sa.LargeBinary),
        sa.Column("cursor", sa.String(512)),
        sa.Column("last_synced_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        owned_fk("consent_id", "consent_records"),
        sa.UniqueConstraint("worker_id", "provider", "consent_id"),
        sa.CheckConstraint("status IN ('active','revoked','expired')"),
    )
    sa.Table(
        "financial_evidence", metadata, *scoped_id(),
        sa.Column("connection_id", sa.Uuid, nullable=False),
        sa.Column("external_id", sa.String(120), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("provenance", sa.String(32), nullable=False),
        sa.Column("parser_version", sa.String(32), nullable=False),
        sa.Column("retain_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sanitized_fields", sa.JSON, nullable=False),
        owned_fk("connection_id", "data_connections"),
        sa.UniqueConstraint("worker_id", "connection_id", "external_id"),
        sa.CheckConstraint("retain_until > observed_at"),
    )
    sa.Table(
        "canonical_transactions", metadata, *scoped_id(), *financial_fields(),
        sa.Column("operation_key", sa.String(100), nullable=False),
        sa.Column("mode", sa.String(16), nullable=False),
        sa.Column("provenance", sa.String(32), nullable=False),
        sa.Column("verification_status", sa.String(32), nullable=False),
        sa.Column("status", sa.String(12), nullable=False),
        sa.Column("review_state", sa.String(16), nullable=False),
        sa.Column("effective_date", sa.Date, nullable=False),
        sa.Column("payout_at", sa.DateTime(timezone=True)),
        sa.Column("received_at", sa.DateTime(timezone=True)),
        sa.Column("incentive_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("tip_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("deduction_amount", sa.Numeric(14, 2), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("voided_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("worker_id", "operation_key"),
        sa.UniqueConstraint("worker_id", "id", "economic_type"),
        sa.UniqueConstraint("worker_id", "id", "source_id"),
        sa.CheckConstraint(f"economic_type IN ({KINDS})"),
        sa.CheckConstraint("mode IN ('synthetic','sandbox','live')"),
        sa.CheckConstraint("review_state IN ('legacy','confirmed')"),
        sa.CheckConstraint(
            "(status = 'posted' AND voided_at IS NULL) OR "
            "(status = 'voided' AND voided_at IS NOT NULL)"
        ),
        sa.CheckConstraint("incentive_amount >= 0 AND tip_amount >= 0 AND deduction_amount >= 0"),
        sa.Index("ix_transactions_worker_date", "worker_id", "effective_date", "id"),
    )
    sa.Table(
        "transaction_candidates", metadata, *scoped_id(), *financial_fields(),
        sa.Column("evidence_id", sa.Uuid, nullable=False),
        sa.Column("transaction_id", sa.Uuid),
        sa.Column("reference", sa.String(120)),
        sa.Column("masked_account", sa.String(8)),
        sa.Column("platform", sa.String(120)),
        sa.Column("confidence", sa.Numeric(5, 4)),
        sa.Column("validation_errors", sa.JSON, nullable=False),
        sa.Column("review_state", sa.String(12), nullable=False),
        sa.Column("version", sa.Integer, nullable=False),
        owned_fk("evidence_id", "financial_evidence"),
        sa.ForeignKeyConstraint(
            ["worker_id", "transaction_id", "economic_type"],
            ["canonical_transactions.worker_id", "canonical_transactions.id",
             "canonical_transactions.economic_type"],
        ),
        sa.UniqueConstraint("worker_id", "evidence_id"),
        sa.UniqueConstraint("worker_id", "transaction_id"),
        sa.CheckConstraint(f"economic_type IN ({KINDS},'unknown')"),
        sa.CheckConstraint("confidence BETWEEN 0 AND 1"),
        sa.CheckConstraint("currency = 'INR'"),
        sa.CheckConstraint(
            "(review_state = 'pending' AND version = 1 AND transaction_id IS NULL) OR "
            "(review_state = 'rejected' AND version = 2 AND transaction_id IS NULL) OR "
            "(review_state = 'confirmed' AND version = 2 AND transaction_id IS NOT NULL)"
        ),
        sa.Index("ix_candidates_worker_transaction", "worker_id", "transaction_id"),
    )
    sa.Table(
        "ledger_projections", metadata, worker_column(),
        sa.Column("transaction_id", sa.Uuid, primary_key=True),
        sa.Column("economic_type", sa.String(24), nullable=False),
        sa.Column("earning_id", sa.Uuid, unique=True),
        sa.Column("expense_id", sa.Uuid, unique=True),
        sa.Column("source_id", sa.Uuid),
        sa.ForeignKeyConstraint(
            ["worker_id", "transaction_id", "source_id"],
            ["canonical_transactions.worker_id", "canonical_transactions.id",
             "canonical_transactions.source_id"],
        ),
        sa.ForeignKeyConstraint(
            ["worker_id", "transaction_id", "economic_type"],
            ["canonical_transactions.worker_id", "canonical_transactions.id",
             "canonical_transactions.economic_type"],
        ),
        sa.ForeignKeyConstraint(
            ["worker_id", "earning_id", "source_id"],
            ["earnings.worker_id", "earnings.id", "earnings.source_id"],
        ),
        owned_fk("source_id", "income_sources"),
        owned_fk("expense_id", "expenses"),
        sa.CheckConstraint(
            "(economic_type = 'earning' AND earning_id IS NOT NULL AND expense_id IS NULL "
            "AND source_id IS NOT NULL) OR "
            "(economic_type = 'expense' AND expense_id IS NOT NULL AND earning_id IS NULL "
            "AND source_id IS NULL)"
        ),
    )
    sa.Table(
        "ledger_operations", metadata, worker_column(),
        sa.Column("key_hash", sa.String(64), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("result", sa.JSON, nullable=False),
        sa.PrimaryKeyConstraint("worker_id", "key_hash"),
    )
