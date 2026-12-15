"""SQLAlchemy ORM tables matching Section 12 of the ShiftShield blueprint."""

from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

from sqlalchemy import (
    Boolean,
    BigInteger,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.types import JSON

from app.core.database import Base


def utcnow() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


MoneyNumeric = Numeric(14, 2)
PercentNumeric = Numeric(7, 2)
# Match the JSON columns created by revision 0001 on both supported databases.
JsonType = JSON()


class Worker(Base):
    """Registered or synthetic gig-worker profile."""

    __tablename__ = "workers"
    __table_args__ = (Index("ix_workers_external_auth_id", "external_auth_id"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    external_auth_id: Mapped[str] = mapped_column(String(120), unique=True)
    preferred_language: Mapped[str] = mapped_column(String(32), default="en")
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False)
    shock_drop_threshold_pct: Mapped[Decimal] = mapped_column(
        PercentNumeric, default=Decimal("25.00")
    )
    obligation_horizon_days: Mapped[int] = mapped_column(Integer, default=14)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    categories: Mapped[list["WorkerCategory"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )
    income_sources: Mapped[list["IncomeSource"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )
    earnings: Mapped[list["Earning"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )
    expenses: Mapped[list["Expense"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )
    obligations: Mapped[list["Obligation"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )
    savings_goals: Mapped[list["SavingsGoal"]] = relationship(
        back_populates="worker", cascade="all, delete-orphan"
    )


class WorkerIdentity(Base):
    """Provider binding kept distinct from legacy self-declared external IDs."""

    __tablename__ = "worker_identities"

    issuer: Mapped[str] = mapped_column(String(264), primary_key=True)
    subject: Mapped[str] = mapped_column(String(255), primary_key=True)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workers.id", ondelete="CASCADE"), unique=True
    )


class WorkerSession(Base):
    """Server-side session lifetime and revocation, using Unix seconds."""

    __tablename__ = "worker_sessions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    issued_at: Mapped[int] = mapped_column(BigInteger)
    expires_at: Mapped[int] = mapped_column(BigInteger)
    revoked_at: Mapped[int | None] = mapped_column(BigInteger)
    provider_digest: Mapped[str | None] = mapped_column(String(64), unique=True)
    retain_until: Mapped[int] = mapped_column(BigInteger, index=True)


class WorkerCategory(Base):
    """Occupational categories chosen by a worker (delivery, driver, freelancer, etc.)."""

    __tablename__ = "worker_categories"
    __table_args__ = (
        UniqueConstraint("worker_id", "category", name="uq_worker_category"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(40))
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    worker: Mapped[Worker] = relationship(back_populates="categories")


class IncomeSource(Base):
    """Platform, employer, client, or manual income source."""

    __tablename__ = "income_sources"
    __table_args__ = (
        Index("ix_income_sources_worker_name", "worker_id", "source_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    source_name: Mapped[str] = mapped_column(String(120))
    work_category: Mapped[str] = mapped_column(String(40))
    connection_type: Mapped[str] = mapped_column(String(32), default="manual")
    connection_status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    worker: Mapped[Worker] = relationship(back_populates="income_sources")
    earnings: Mapped[list["Earning"]] = relationship(back_populates="source")


class Earning(Base):
    """Individual earning or payout record with provenance and verification status."""

    __tablename__ = "earnings"
    __table_args__ = (
        Index("ix_earnings_worker_earned_at", "worker_id", "earned_at"),
        UniqueConstraint(
            "worker_id",
            "source_id",
            "reference_id",
            name="uq_earnings_worker_source_ref",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    source_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("income_sources.id", ondelete="RESTRICT"), index=True
    )
    gross_amount: Mapped[Decimal] = mapped_column(MoneyNumeric)
    incentive_amount: Mapped[Decimal] = mapped_column(MoneyNumeric, default=Decimal("0.00"))
    tip_amount: Mapped[Decimal] = mapped_column(MoneyNumeric, default=Decimal("0.00"))
    deduction_amount: Mapped[Decimal] = mapped_column(MoneyNumeric, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    earned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    payout_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reference_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), default="manual")
    data_provenance: Mapped[str] = mapped_column(String(32), default="manual")
    notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    worker: Mapped[Worker] = relationship(back_populates="earnings")
    source: Mapped[IncomeSource] = relationship(back_populates="earnings")


class Expense(Base):
    """Recorded expense separating work-related costs from household and obligations."""

    __tablename__ = "expenses"
    __table_args__ = (
        Index("ix_expenses_worker_spent_at", "worker_id", "spent_at"),
        Index("ix_expenses_worker_type", "worker_id", "expense_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    category: Mapped[str] = mapped_column(String(64))
    amount: Mapped[Decimal] = mapped_column(MoneyNumeric)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    expense_type: Mapped[str] = mapped_column(String(32))
    spent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    source: Mapped[str] = mapped_column(String(32), default="manual")
    data_provenance: Mapped[str] = mapped_column(String(32), default="manual")
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    worker: Mapped[Worker] = relationship(back_populates="expenses")


class Obligation(Base):
    """Recurring or one-time financial commitment (rent, EMI, bills, family)."""

    __tablename__ = "obligations"
    __table_args__ = (
        Index("ix_obligations_worker_due_date", "worker_id", "due_date"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    title: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(40))
    amount: Mapped[Decimal] = mapped_column(MoneyNumeric)
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    due_date: Mapped[date] = mapped_column(Date)
    frequency: Mapped[str] = mapped_column(String(24), default="monthly")
    is_essential: Mapped[bool] = mapped_column(Boolean, default=True)
    status: Mapped[str] = mapped_column(String(24), default="upcoming")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    worker: Mapped[Worker] = relationship(back_populates="obligations")


class SavingsGoal(Base):
    """Emergency reserve or savings goal configured by the worker."""

    __tablename__ = "savings_goals"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    goal_name: Mapped[str] = mapped_column(String(120))
    target_amount: Mapped[Decimal] = mapped_column(MoneyNumeric)
    current_amount: Mapped[Decimal] = mapped_column(MoneyNumeric, default=Decimal("0.00"))
    currency: Mapped[str] = mapped_column(String(8), default="INR")
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    worker: Mapped[Worker] = relationship(back_populates="savings_goals")


class FinancialAlert(Base):
    """Explainable income shock or cash-flow stress alert."""

    __tablename__ = "financial_alerts"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    alert_type: Mapped[str] = mapped_column(String(48))
    severity: Mapped[str] = mapped_column(String(24))
    baseline_period: Mapped[str] = mapped_column(String(64))
    comparison_period: Mapped[str] = mapped_column(String(64))
    baseline_value: Mapped[Decimal] = mapped_column(MoneyNumeric)
    recent_value: Mapped[Decimal] = mapped_column(MoneyNumeric)
    percentage_change: Mapped[Decimal] = mapped_column(PercentNumeric)
    evidence_json: Mapped[dict] = mapped_column(JsonType, default=dict)
    explanation: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(24), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ScenarioRun(Base):
    """Stored what-if simulation inputs, outputs, and explicit assumptions."""

    __tablename__ = "scenario_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    scenario_type: Mapped[str] = mapped_column(String(48))
    input_json: Mapped[dict] = mapped_column(JsonType, default=dict)
    result_json: Mapped[dict] = mapped_column(JsonType, default=dict)
    assumptions_json: Mapped[dict] = mapped_column(JsonType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ConsentRecord(Base):
    """Explicit data consent and revocation log per data source."""

    __tablename__ = "consent_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    data_source: Mapped[str] = mapped_column(String(120))
    purpose: Mapped[str] = mapped_column(String(255))
    data_categories: Mapped[list] = mapped_column(JsonType, default=list)
    consent_status: Mapped[str] = mapped_column(String(24), default="granted")
    granted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class AuditEvent(Base):
    """Append-only audit trail for imports, edits, and partner actions."""

    __tablename__ = "audit_events"
    __table_args__ = (
        Index("ix_audit_events_worker_created", "worker_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    worker_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("workers.id", ondelete="CASCADE"), index=True
    )
    actor_type: Mapped[str] = mapped_column(String(32))
    event_type: Mapped[str] = mapped_column(String(64))
    resource_type: Mapped[str] = mapped_column(String(48))
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_metadata: Mapped[dict] = mapped_column(JsonType, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
