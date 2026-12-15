"""Worker onboarding and profile schemas."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import WorkCategory


class WorkerCategoryIn(BaseModel):
    category: WorkCategory
    description: str | None = Field(default=None, max_length=255)


class WorkerCategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    category: WorkCategory
    description: str | None = None
    created_at: datetime


class WorkerCreate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    external_auth_id: str = Field(min_length=3, max_length=120)
    preferred_language: str = Field(default="en", min_length=2, max_length=32)
    categories: list[WorkerCategoryIn] = Field(default_factory=list)


class WorkerUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=32)
    categories: list[WorkerCategoryIn] | None = None


class WorkerPreferencesUpdate(BaseModel):
    shock_drop_threshold_pct: Decimal | None = Field(
        default=None, gt=Decimal("0.00"), le=Decimal("95.00")
    )
    obligation_horizon_days: int | None = Field(default=None, ge=1, le=60)


class WorkerOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str | None = None
    external_auth_id: str
    preferred_language: str
    is_synthetic: bool
    shock_drop_threshold_pct: Decimal = Decimal("25.00")
    obligation_horizon_days: int = 14
    created_at: datetime
    updated_at: datetime
    categories: list[WorkerCategoryOut] = Field(default_factory=list)


class WorkerOnboardingResponse(BaseModel):
    worker: WorkerOut
    access_token: str
    token_type: str = "bearer"


class DemoProfileSummary(BaseModel):
    worker: WorkerOut
    access_token: str
    token_type: str = "bearer"
    note: str
