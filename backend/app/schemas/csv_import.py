"""Schemas for CSV earning import preview, validation, and deduplicated commit."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode


class CsvImportPreviewRequest(BaseModel):
    source_id: uuid.UUID
    csv_content: str = Field(min_length=1, max_length=1_000_000)
    default_currency: CurrencyCode = "INR"


class CsvPreviewRow(BaseModel):
    row_number: int
    bonus_amount: Decimal | None = None
    status: str  # ready, duplicate, invalid
    reason: str | None = None
    reference_id: str | None = None
    fingerprint: str | None = None
    gross_amount: Decimal | None = None
    incentive_amount: Decimal = Decimal("0.00")
    tip_amount: Decimal = Decimal("0.00")
    deduction_amount: Decimal = Decimal("0.00")
    currency: str = "INR"
    earned_at: datetime | None = None
    payout_at: datetime | None = None
    notes: str | None = None


class CsvImportPreviewResponse(BaseModel):
    source_id: uuid.UUID
    source_name: str
    total_rows: int
    review_count: int = 0
    ready_count: int
    duplicate_count: int
    invalid_count: int
    total_ready_gross_income: Decimal
    total_ready_deductions: Decimal
    currency: str
    rows: list[CsvPreviewRow] = Field(default_factory=list)


class CsvImportCommitRequest(BaseModel):
    connection_id: uuid.UUID | None = None
    source_id: uuid.UUID
    csv_content: str = Field(min_length=1, max_length=1_000_000)
    default_currency: CurrencyCode = "INR"
    confirmed: bool = True


class CsvImportCommitResponse(BaseModel):
    source_id: uuid.UUID
    imported_count: int
    skipped_duplicate_count: int
    skipped_invalid_count: int
    imported_earning_ids: list[uuid.UUID] = Field(default_factory=list)
    data_provenance: str = "imported"
    verification_status: str = "imported"
