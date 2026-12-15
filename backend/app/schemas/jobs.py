"""Only typed financial events may cross the durable queue boundary."""
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.extraction import DocumentFacts
from app.schemas.common import ExpenseType, NonNegativeMoney
from app.schemas.bank import BankEvidence
from app.schemas.ledger import EvidenceImport, EarningBreakdown, SettlementDetails, Instant, LedgerContract

Scenario = Literal["normal", "transient", "permanent"]


class SyncRequest(LedgerContract):
    scenario: Scenario = "normal"


class SelectedMessage(LedgerContract):
    kind: Literal["message"]
    connection_id: UUID
    source_id: UUID | None = None
    text: str


class SelectedCsv(LedgerContract):
    kind: Literal["csv"]
    connection_id: UUID
    source_id: UUID
    csv_content: str


class SelectedDocument(LedgerContract):
    facts: DocumentFacts | None = None
    kind: Literal["document"]
    connection_id: UUID
    document_id: str = Field(pattern="^[0-9a-f]{64}$")
    occurred_at: AwareDatetime
    amount: NonNegativeMoney
    confidence: Decimal | None = Field(default=None, ge=0, le=1, decimal_places=4)
    source_id: UUID | None = None
    incentive_amount: NonNegativeMoney = Decimal("0.00")
    tip_amount: NonNegativeMoney = Decimal("0.00")
    deduction_amount: NonNegativeMoney = Decimal("0.00")
    settlement: SettlementDetails | None = None
    category: Literal["Fuel", "Mobile data", "Food / Groceries", "Vehicle maintenance", "Other Expense"] | None = None
    expense_type: ExpenseType | None = None

    @model_validator(mode="after")
    def require_stated_components(self):
        if self.settlement and not {"incentive_amount", "deduction_amount"} <= self.model_fields_set:
            raise ValueError("Enter the stated incentives and deductions to review a settlement")
        return self


class SelectedSms(LedgerContract):
    """An explicitly approved on-device preview with no free-text fields."""

    kind: Literal["sms"]
    connection_id: UUID
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    date: str = Field(pattern=r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$")
    amount: str = Field(pattern=r"^(0|[1-9][0-9]{0,11})\.[0-9]{2}$")
    direction: Literal["credit", "debit"]
    economic_type: Literal["earning", "expense", "transfer", "payout_receipt"]
    category: Literal["Fuel", "Vehicle maintenance", "Food / Groceries", "Other Expense"] | None = None
    source_id: UUID | None = None


Selection = Annotated[SelectedMessage | SelectedCsv | SelectedDocument | SelectedSms, Field(discriminator="kind")]


class QueueEvent(EvidenceImport):
    facts: DocumentFacts | None = None
    csv_bonus: NonNegativeMoney | None = None
    breakdown: EarningBreakdown | None = None
    confidence: Decimal | None = Field(default=None, ge=0, le=1, decimal_places=4)
    bank: BankEvidence | None = None
    parser: Literal["fixture", "message", "csv", "document", "gmail", "sms", "bank_statement", "aa_fixture"]


class JobOut(LedgerContract):
    id: UUID
    connection_id: UUID
    kind: Literal["sync", "message", "csv", "document"]
    status: Literal["queued", "running", "retry", "succeeded", "dead_letter", "cancelled"]
    attempts: int
    available_at: Instant
    processed: int
    error_category: str | None
    created_at: Instant
    finished_at: Instant | None


class HealthOut(LedgerContract):
    connection_id: UUID
    status: Literal["ready", "revoked", "expired", "unavailable"]
    last_synced_at: Instant | None
    has_more: bool
    revocation_pending: bool = False
