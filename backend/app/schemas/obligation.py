"""Obligations and reserve goal schemas."""

from datetime import date, datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import (
    CurrencyCode,
    NonNegativeMoney,
    ObligationCategory,
    ObligationFrequency,
    ObligationStatus,
    PositiveMoney,
)


class ObligationCreate(BaseModel):
    title: str = Field(min_length=1, max_length=120)
    category: ObligationCategory
    amount: PositiveMoney
    currency: CurrencyCode = "INR"
    due_date: date
    frequency: ObligationFrequency = ObligationFrequency.MONTHLY
    is_essential: bool = True
    status: ObligationStatus = ObligationStatus.UPCOMING


class ObligationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=120)
    category: ObligationCategory | None = None
    amount: PositiveMoney | None = None
    due_date: date | None = None
    frequency: ObligationFrequency | None = None
    is_essential: bool | None = None
    status: ObligationStatus | None = None


class ObligationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    title: str
    category: ObligationCategory
    amount: Decimal
    currency: str
    due_date: date
    frequency: ObligationFrequency
    is_essential: bool
    status: ObligationStatus
    created_at: datetime
    updated_at: datetime


class SavingsGoalCreate(BaseModel):
    goal_name: str = Field(min_length=1, max_length=120)
    target_amount: PositiveMoney
    current_amount: NonNegativeMoney = Decimal("0.00")
    currency: CurrencyCode = "INR"
    target_date: date | None = None


class SavingsGoalUpdate(BaseModel):
    goal_name: str | None = Field(default=None, min_length=1, max_length=120)
    target_amount: PositiveMoney | None = None
    current_amount: NonNegativeMoney | None = None
    target_date: date | None = None


class SavingsGoalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    goal_name: str
    target_amount: Decimal
    current_amount: Decimal
    currency: str
    target_date: date | None = None
    created_at: datetime
    updated_at: datetime
