"""Settlement commands use exact INR strings and worker-confirmed changes."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, StrictBool, model_validator

from app.schemas.bank import Money, StrictModel
from app.schemas.ledger import Instant

Amount = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,12})\.[0-9]{2}$")]
Status = Literal["pending", "partially_received", "matched", "adjusted", "overdue", "disputed",
                 "reversed", "overpaid"]


class Create(StrictModel):
    earning_id: UUID
    due_date: date
    expected_amount: Amount


class Change(StrictModel):
    version: int = Field(ge=1, strict=True)


class Adjustment(Change):
    action: Literal["adjust"]
    due_date: date
    expected_amount: Amount
    reason: Literal["platform_update", "entry_correction", "confirmed_cancellation"]
    statement_candidate_id: UUID | None = None

    @model_validator(mode="after")
    def check_cancellation(self):
        if (self.expected_amount == "0.00") != (self.reason == "confirmed_cancellation"):
            raise ValueError("Use confirmed cancellation only for a zero expectation")
        return self


class Payment(Change):
    action: Literal["receipt", "reversal"]
    transaction_id: UUID
    amount: Money


Update = Annotated[Adjustment | Payment, Field(discriminator="action")]


class PaymentOut(StrictModel):
    transaction_id: UUID
    amount: str
    posted_at: Instant


class Comparison(StrictModel):
    component: Literal["deductions", "incentives"]
    expected: str
    revised: str
    difference: str


class DecisionOut(StrictModel):
    action: str
    at: Instant
    reason: str | None = None
    amount: str | None = None
    due_date: date | None = None


class SettlementOut(StrictModel):
    id: UUID
    earning_id: UUID
    source_name: str
    expected_candidate_id: UUID | None
    adjustment_candidate_id: UUID | None
    original_due_date: date
    due_date: date
    original_expected: str
    expected: str
    received: str
    reversed_amount: str
    net_received: str
    difference: str
    status: Status
    as_of_date: date
    days_past_due: int
    receipts: list[PaymentOut]
    reversals: list[PaymentOut]
    components: list[Comparison]
    history: list[DecisionOut]
    version: int
    grievance_id: str | None


class EarningOption(StrictModel):
    earning_id: UUID
    source_name: str
    earned_date: date
    due_date: date | None
    expected_amount: str
    based_on_statement: bool


class RevisionOption(StrictModel):
    candidate_id: UUID
    observed_at: Instant
    due_date: date | None
    expected_amount: str


class Draft(StrictModel):
    settlement_id: UUID
    snapshot: str
    subject: str
    description: str
    next_authorized_contact: str
    earning_id: UUID
    receipt_ids: list[UUID]
    reversal_ids: list[UUID]


class ConfirmDraft(StrictModel):
    snapshot: str = Field(pattern=r"^[a-f0-9]{64}$")
    confirmed: StrictBool
