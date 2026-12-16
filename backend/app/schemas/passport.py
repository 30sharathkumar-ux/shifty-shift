"""Schemas for Phase 17 Worker-Controlled Income Passport."""

from datetime import date, datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode


class PassportSourceCoverage(BaseModel):
    source_name: str
    work_category: str
    earned_gross: Decimal
    earned_net_of_deductions: Decimal
    record_count: int
    provenance_counts: dict[str, int] = Field(default_factory=dict)
    verification_level: str  # partner_verified, imported_statement, self_reported


class PassportPreviewOut(BaseModel):
    worker_label: str
    is_synthetic: bool
    period_start: date
    period_end: date
    currency: str
    earned_gross: Decimal
    platform_deductions: Decimal
    earned_net: Decimal
    received_cash: Decimal
    recorded_work_costs: Decimal
    net_work_earnings: Decimal
    personal_expenses: Decimal
    remaining_recorded_cash: Decimal
    overall_verification_status: str
    coverage_days_with_records: int
    total_period_days: int
    provenance_summary: dict[str, int] = Field(default_factory=dict)
    source_coverage: list[PassportSourceCoverage] = Field(default_factory=list)
    missing_data_disclosures: list[str] = Field(default_factory=list)
    privacy_notice: str
    disclaimer: str


class PassportExportRequest(BaseModel):
    period_start: date | None = None
    period_end: date | None = None
    currency: CurrencyCode = "INR"
    purpose: str = Field(min_length=3, max_length=160)
    recipient_label: str | None = Field(default=None, max_length=120)
    expires_in_hours: int = Field(default=72, ge=1, le=720)
    worker_reviewed: bool


class PassportExportOut(BaseModel):
    passport_id: uuid.UUID
    share_token: str
    share_url: str
    purpose: str
    recipient_label: str | None = None
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime
    preview: PassportPreviewOut
    plain_text_export: str
    csv_export: str


class PassportRecordSummary(BaseModel):
    passport_id: uuid.UUID
    period_start: date
    period_end: date
    currency: str
    purpose: str
    recipient_label: str | None = None
    is_synthetic: bool
    status: str  # active, expired, revoked
    expires_at: datetime
    revoked_at: datetime | None = None
    created_at: datetime


class SharedPassportOut(BaseModel):
    passport_id: uuid.UUID
    purpose: str
    recipient_label: str | None = None
    is_synthetic: bool
    expires_at: datetime
    created_at: datetime
    preview: PassportPreviewOut
