"""Version 1 API contracts. Imports are structured synthetic observations only."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AfterValidator, AwareDatetime, BaseModel, ConfigDict, Field, field_validator, model_serializer, model_validator,
)

from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.schemas.common import DataProvenance, ExpenseType
from app.schemas.bank import BankEvidence
from app.schemas.financial_extraction import CorrectionLabel, Extraction

Instant = Annotated[datetime, AfterValidator(utc)]
EconomicType = Literal[
    "earning", "expense", "payout_receipt", "transfer", "refund", "reversal",
    "loan_proceeds", "loan_repayment",
]
Direction = Literal["credit", "debit"]
Identifier = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_.:-]{1,120}$")]


class LedgerContract(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    schema_version: Literal[1] = 1

    @field_validator("schema_version", mode="before")
    @classmethod
    def integer_version(cls, value):
        if type(value) is not int:
            raise ValueError("Expected an integer schema version")
        return value


class ConnectionCreate(LedgerContract):
    provider: Literal["synthetic"]
    scope: Literal["fixture_import"]
    consent_id: UUID


class ConnectionOut(LedgerContract):
    provider: Literal["synthetic", "gmail", "bank_statement", "aa_fixture"]
    scope: Literal["fixture_import", "gmail_readonly", "statement_review", "aa_deposit_fixture"]
    consent_id: UUID
    id: UUID
    status: Literal["active", "revoked", "expired"]
    created_at: Instant
    expires_at: Instant | None
    last_synced_at: Instant | None


class Observation(LedgerContract):
    economic_type: EconomicType | Literal["unknown"]
    direction: Direction
    currency: Literal["INR"]
    source_id: UUID | None = None
    category: str | None = Field(default=None, min_length=1, max_length=64)
    expense_type: ExpenseType | None = None
    reference: Identifier | None = None
    masked_account: str | None = Field(default=None, pattern=r"^\*{4}[0-9]{4}$")
    platform: str | None = Field(default=None, min_length=1, max_length=120)


class EvidenceImport(Observation):
    connection_id: UUID
    external_id: Identifier
    amount: str = Field(pattern=r"^(0|[1-9][0-9]{0,11})\.[0-9]{2}$")
    occurred_at: AwareDatetime

    @field_validator("occurred_at", mode="before")
    @classmethod
    def require_iso_time(cls, value):
        if isinstance(value, datetime) or (isinstance(value, str) and "T" in value):
            return value
        raise ValueError("Expected an ISO timestamp with offset")

    @field_validator("occurred_at")
    @classmethod
    def normalize_instant(cls, value: datetime) -> datetime:
        try:
            instant = utc(value)
            instant.astimezone(KOLKATA)
            return instant
        except OverflowError as exc:
            raise ValueError("Timestamp out of range") from exc

    @model_validator(mode="after")
    def validate_event(self) -> "EvidenceImport":
        if Decimal(self.amount) <= 0:
            raise ValueError("Amount must be positive")
        if self.economic_type == "earning":
            if self.direction != "credit" or self.source_id is None:
                raise ValueError("Earnings require a source and credit direction")
        elif self.source_id is not None:
            raise ValueError("Source applies only to earnings")
        if self.economic_type == "expense":
            if self.direction != "debit" or not self.expense_type or not (self.category or "").strip():
                raise ValueError("Incomplete expense classification")
        elif self.expense_type is not None:
            raise ValueError("Unexpected expense type")
        if self.economic_type in {"payout_receipt", "loan_proceeds"} and self.direction != "credit":
            raise ValueError("Expected a credit")
        if self.economic_type == "loan_repayment" and self.direction != "debit":
            raise ValueError("Expected a debit")
        return self


class SettlementDetails(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bonus_amount: str = Field(pattern=r"^(0|[1-9][0-9]{0,11})\.[0-9]{2}$")
    expected_payout: str | None = Field(default=None, pattern=r"^(0|[1-9][0-9]{0,11})\.[0-9]{2}$")
    expected_payout_at: AwareDatetime | None = None


class EarningBreakdown(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gross_amount: str
    incentive_amount: str
    tip_amount: str
    deduction_amount: str
    payout_at: Instant | None = None
    settlement: SettlementDetails | None = None


class CandidateOut(Observation):
    extraction: Extraction | None = None
    breakdown: EarningBreakdown | None = None
    bank: BankEvidence | None = None
    id: UUID
    evidence_id: UUID
    amount: Decimal
    occurred_at: Instant
    confidence: Decimal | None
    validation_errors: list[str]
    review_state: Literal["pending", "confirmed", "rejected"]
    transaction_id: UUID | None
    version: int

    @model_validator(mode="before")
    @classmethod
    def redact_expired_metadata(cls, row):
        if hasattr(row, "evidence") and not row.evidence.available:
            fields = {field: getattr(row, field) for field in cls.model_fields if hasattr(row, field)}
            fields.update(reference=None, masked_account=None, platform=None, confidence=None)
            return fields
        return row

    @model_serializer(mode="wrap")
    def omit_absent_metadata(self, serialize):
        fields = serialize(self)
        if self.extraction is None:
            fields.pop("extraction", None)
        if self.bank is None:
            fields.pop("bank", None)
        return fields


class CandidateReview(LedgerContract):
    decision: Literal["confirm", "reject"]
    version: int = Field(ge=1, le=2147483647, strict=True)
    correction: CorrectionLabel | None = None
    allow_evaluation: bool = Field(default=False, strict=True)

    @model_serializer(mode="wrap")
    def omit_unused_correction(self, serialize):
        fields = serialize(self)
        if self.correction is None:
            fields.pop("correction", None)
            fields.pop("allow_evaluation", None)
        return fields

    @model_validator(mode="after")
    def validate_correction(self):
        if (self.correction and self.decision != "confirm") or (self.allow_evaluation and not self.correction):
            raise ValueError("Evaluation requires a confirmed correction")
        return self


class EvidenceOut(LedgerContract):
    id: UUID
    connection_id: UUID
    observed_at: Instant
    provenance: DataProvenance
    parser_version: str
    retain_until: Instant
    sanitized_fields: dict[str, str | dict]

    @field_validator("sanitized_fields", mode="before")
    @classmethod
    def public_fields(cls, fields):
        money_keys = {"gross_amount", "incentive_amount", "tip_amount", "deduction_amount"}
        public = {key: fields[key] for key in money_keys | {"economic_type", "direction", "payout_at"} if key in fields}
        if isinstance(fields.get("settlement"), dict):
            settlement = SettlementDetails.model_validate(fields["settlement"])
            public["settlement"] = settlement.model_dump(mode="json", exclude_none=True)
        return public


class ProjectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    earning_id: UUID | None
    expense_id: UUID | None


class TransactionOut(LedgerContract):
    id: UUID
    economic_type: EconomicType
    direction: Direction
    amount: Decimal
    incentive_amount: Decimal
    tip_amount: Decimal
    deduction_amount: Decimal
    currency: str
    source_id: UUID | None
    category: str | None
    expense_type: ExpenseType | None
    occurred_at: Instant
    effective_date: date
    payout_at: Instant | None
    received_at: Instant | None
    created_at: Instant
    mode: Literal["synthetic", "sandbox", "live"]
    provenance: DataProvenance
    verification_status: str
    review_state: Literal["legacy", "confirmed"]
    status: Literal["posted", "voided"]
    voided_at: Instant | None
    projection: ProjectionOut | None = None
