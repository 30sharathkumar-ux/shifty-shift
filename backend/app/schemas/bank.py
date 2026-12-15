"""Phase 07 synthetic bank evidence and consent contracts."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

BankChannel = Literal["bank_statement", "aa_fixture"]
BANK_PROVIDERS = {"bank_statement": "statement_review", "aa_fixture": "aa_deposit_fixture"}
Money = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,11})\.[0-9]{2}$")]
Balance = Annotated[str, Field(pattern=r"^-?(0|[1-9][0-9]{0,11})\.[0-9]{2}$")]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class BankConsentRequest(StrictModel):
    from_date: date
    to_date: date

    @model_validator(mode="after")
    def bounded_period(self):
        if not 0 <= (self.to_date - self.from_date).days <= 365:
            raise ValueError("Use a date range of up to 366 days")
        return self


class BankRow(StrictModel):
    transaction_date: date
    value_date: date | None = None
    description: str = Field(min_length=1, max_length=120)
    amount: Money
    direction: Literal["credit", "debit"]
    reference: str = Field(pattern=r"^[A-Za-z0-9._:-]{1,80}$")
    balance: Balance | None = None
    available_balance: Balance | None = None


class StatementRow(BankRow):
    classification: str | None = None
    economic_type: Literal["payout_receipt", "transfer", "refund", "reversal", "loan_proceeds",
                           "loan_repayment", "expense", "unknown"]
    expense_type: Literal["work_related", "household", "financial_obligation"] | None = None


class StatementPreview(StrictModel):
    masked_account: str = Field(pattern=r"^\*{4}[0-9]{4}$")
    account_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    rows: list[StatementRow]
    opening_balance: Balance | None
    closing_balance: Balance | None
    total_credits: str
    total_debits: str
    balance_status: Literal["verified", "partial", "inconsistent"]
    issues: list[str]
    fingerprint: str


class BankEvidence(StrictModel):
    origin: Literal["uploaded_statement", "simulated_aa"]
    account_key: str = Field(pattern=r"^[0-9a-f]{64}$")
    description: str = Field(max_length=120)
    value_date: date | None = None
    balance: Balance | None = None
    available_balance: Balance | None = None


class StatementCommit(StrictModel):
    connection_id: UUID
    fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    kind: Literal["csv"] = "csv"
