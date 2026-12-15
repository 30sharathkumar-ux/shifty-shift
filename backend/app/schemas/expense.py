"""Expense ledger schemas."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import CurrencyCode, DataProvenance, ExpenseSource, ExpenseType, PositiveMoney


class ExpenseCreate(BaseModel):
    category: str = Field(min_length=1, max_length=64)
    amount: PositiveMoney
    currency: CurrencyCode = "INR"
    expense_type: ExpenseType
    spent_at: datetime
    source: ExpenseSource = ExpenseSource.MANUAL
    data_provenance: DataProvenance = DataProvenance.MANUAL
    description: str | None = Field(default=None, max_length=255)

    @field_validator("data_provenance")
    @classmethod
    def forbid_partner_claim(cls, value):
        if value == DataProvenance.PARTNER_VERIFIED:
            raise ValueError("Partner verification requires authorized source evidence")
        return value


class ExpenseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    category: str
    amount: Decimal
    currency: str
    expense_type: ExpenseType
    spent_at: datetime
    source: ExpenseSource
    data_provenance: DataProvenance
    description: str | None = None
    created_at: datetime
