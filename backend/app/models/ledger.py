"""Worker-owned ledger mapped to the v1 relational contract."""

from app.core.database import Base
from app.models.evidence_v1 import retention_columns
from app.models.settlements_v1 import define_settlements
from app.models.work_sessions_v1 import define_work_sessions
from app.models.ledger_backfill_v1 import utc
from app.models.tables import utcnow
from app.models.ledger_v1 import define_tables
from app.models.extraction_v1 import define_extractions
from app.models.reconciliation_v1 import allow_multiple_observations, define_changes
from app.models.jobs_v1 import define_jobs
from app.models.gmail_v1 import define_attempts
from sqlalchemy.orm import relationship

define_tables(Base.metadata)
retention_columns(Base.metadata)
define_settlements(Base.metadata)
define_work_sessions(Base.metadata)
allow_multiple_observations(Base.metadata.tables["transaction_candidates"])


class ReconciliationChange(Base):
    __table__ = define_changes(Base.metadata)


class DataConnection(Base):
    __table__ = Base.metadata.tables["data_connections"]


class FinancialEvidence(Base):
    __table__ = Base.metadata.tables["financial_evidence"]


    @property
    def available(self):
        return self.redacted_at is None and utc(self.retain_until) > utcnow()


class CandidateExtraction(Base):
    __table__ = define_extractions(Base.metadata)


class TransactionCandidate(Base):
    __table__ = Base.metadata.tables["transaction_candidates"]
    evidence = relationship(FinancialEvidence, viewonly=True, lazy="selectin")
    analysis = relationship(CandidateExtraction, uselist=False, lazy="selectin")

    @property
    def extraction(self):
        if not self.analysis or not self.evidence.available:
            return None
        return self.analysis.snapshot | {"corrected_label": self.analysis.corrected_label}

    @property
    def bank(self):
        if not self.evidence.available:
            return None
        fields = self.evidence.sanitized_fields
        if "bank_origin" not in fields:
            return None
        return {key.removeprefix("bank_"): value for key, value in fields.items() if key.startswith("bank_")}

    @property
    def breakdown(self):
        if not self.evidence.available:
            return None
        fields = self.evidence.sanitized_fields
        if "gross_amount" in fields:
            return {k: fields[k] for k in (
                "gross_amount", "incentive_amount", "tip_amount", "deduction_amount", "payout_at", "settlement"
            ) if k in fields}
        return None


class IngestionJob(Base):
    __table__ = define_jobs(Base.metadata)


class GmailOAuthAttempt(Base):
    __table__ = define_attempts(Base.metadata)


class CanonicalTransaction(Base):
    __table__ = Base.metadata.tables["canonical_transactions"]


class PlatformSettlement(Base):
    __table__ = Base.metadata.tables["platform_settlements"]


class SettlementReversal(Base):
    __table__ = Base.metadata.tables["settlement_reversals"]


class WorkSession(Base):
    __table__ = Base.metadata.tables["work_sessions"]


class WorkSessionEntry(Base):
    __table__ = Base.metadata.tables["work_session_entries"]


class LedgerProjection(Base):
    __table__ = Base.metadata.tables["ledger_projections"]


class LedgerOperation(Base):
    __table__ = Base.metadata.tables["ledger_operations"]
