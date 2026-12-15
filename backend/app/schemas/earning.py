"""Earning ledger schemas with provenance and verification rules."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.common import (
    CurrencyCode,
    DataProvenance,
    NonNegativeMoney,
    VerificationStatus,
)


class EarningCreate(BaseModel):
    source_id: uuid.UUID
    gross_amount: NonNegativeMoney
    incentive_amount: NonNegativeMoney = Decimal("0.00")
    tip_amount: NonNegativeMoney = Decimal("0.00")
    deduction_amount: NonNegativeMoney = Decimal("0.00")
    currency: CurrencyCode = "INR"
    earned_at: datetime
    payout_at: datetime | None = None
    reference_id: str | None = Field(default=None, max_length=120)
    verification_status: VerificationStatus = VerificationStatus.MANUAL
    data_provenance: DataProvenance = DataProvenance.MANUAL
    notes: str | None = Field(default=None, max_length=255)

    @model_validator(mode="after")
    def validate_provenance_consistency(self) -> "EarningCreate":
        if (self.verification_status == VerificationStatus.PARTNER_VERIFIED
                or self.data_provenance == DataProvenance.PARTNER_VERIFIED):
            raise ValueError("Partner verification requires authorized source evidence")
        if self.gross_amount + self.incentive_amount + self.tip_amount <= Decimal("0.00"):
            raise ValueError("At least one of gross_amount, incentive_amount, or tip_amount must be > 0")
        return self


class EarningOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    source_id: uuid.UUID
    gross_amount: Decimal
    incentive_amount: Decimal
    tip_amount: Decimal
    deduction_amount: Decimal
    currency: str
    earned_at: datetime
    payout_at: datetime | None = None
    reference_id: str | None = None
    verification_status: VerificationStatus
    data_provenance: DataProvenance
    notes: str | None = None
    created_at: datetime
