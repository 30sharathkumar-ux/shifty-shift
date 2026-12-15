"""Normalized evidence v1. Classification and source facts have separate fields."""
from datetime import date
from typing import Literal

from pydantic import AwareDatetime, Field, StrictBool

from app.schemas.bank import Balance, Money, StrictModel

CorrectionLabel = Literal[
    "gig_payout", "other_income", "work_expense", "personal_expense", "refund",
    "reversal", "internal_transfer", "loan_proceeds", "loan_repayment",
    "insurance_premium", "savings_transfer",
]
Label = CorrectionLabel | Literal[
    "gig_earnings", "pending_settlement", "movement", "other_expense", "failed", "pending", "unknown",
]
Status = Literal["recorded", "earned", "received", "pending", "failed", "uncertain"]


class Components(StrictModel):
    base: Money
    incentives: Money
    bonuses: Money | None
    tips: Money
    deductions: Money
    expected_payout: Money | None
    expected_payout_at: AwareDatetime | None


class Extraction(StrictModel):
    contract: Literal["financial-v1"] = "financial-v1"
    parser_version: str
    amount: Money
    currency: Literal["INR"]
    occurred_at: AwareDatetime
    direction: Literal["credit", "debit"]
    status: Status
    classification: Label
    economic_type: str
    expense_type: str | None
    reference: str | None
    counterparty: str | None
    platform: str | None
    value_date: date | None = None
    available_balance: Balance | None = None
    components: Components | None = None
    provenance: dict[str, str]
    confidence_band: Literal["supported", "review", "abstain"]
    reasons: list[str]
    corrections: list[CorrectionLabel]
    can_suggest: bool = False
    corrected_label: CorrectionLabel | None = None


class SuggestionRequest(StrictModel):
    allow_external_processing: StrictBool


class Suggestion(StrictModel):
    classification: CorrectionLabel
    cue: str = Field(pattern="^[a-z]{2,20}$")
