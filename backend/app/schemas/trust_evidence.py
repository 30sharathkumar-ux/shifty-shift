"""Public, allowlisted evidence and audit fields."""

from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from app.schemas.financial_extraction import CorrectionLabel
from app.schemas.ledger import Instant, TransactionOut

SourceTrust = Literal["worker_reported", "unverified_alert", "uploaded_document",
                      "imported_file", "simulated", "historical_record"]
Mode = Literal["synthetic", "sandbox", "live"]


class EvidenceAmounts(BaseModel):
    amount: Decimal
    currency: str
    gross_amount: Decimal | None = None
    incentive_amount: Decimal | None = None
    tip_amount: Decimal | None = None
    deduction_amount: Decimal | None = None
    expected_payout: Decimal | None = None


class EvidenceTrace(BaseModel):
    evidence_id: UUID | None
    source: str
    source_trust: SourceTrust
    observed_at: Instant
    retain_until: Instant | None
    removed_at: Instant | None
    freshness: Literal["retained", "expired", "deleted", "ledger_record"]
    connection_status: Literal["active", "revoked", "expired"] | None
    provenance: str
    confidence_band: Literal["supported", "review", "abstain"] | None
    parser_confidence: Decimal | None
    amount_basis: Literal["source_field", "sum_of_components", "ledger_fields"] | None
    amounts: EvidenceAmounts | None
    current: bool


class EvidenceAudit(BaseModel):
    action: str
    actor: Literal["worker", "system"]
    at: Instant
    evidence_id: UUID | None = None
    previous_id: UUID | None = None
    transaction_id: UUID | None = None
    classification: str | None = None


class LedgerCorrection(BaseModel):
    candidate_id: UUID
    revision: int
    classifications: list[CorrectionLabel | Literal["original"]]


class LedgerDetail(BaseModel):
    transaction: TransactionOut
    original_mode: Mode
    evidence: list[EvidenceTrace]
    audit: list[EvidenceAudit]
    correction: LedgerCorrection | None
