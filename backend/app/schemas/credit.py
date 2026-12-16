"""Schemas for Phase 18 Credit Readiness and Sandbox Partner Applications."""

from datetime import datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode, PositiveMoney


class CreditReadinessOut(BaseModel):
    worker_id: uuid.UUID
    currency: str
    is_synthetic: bool
    live_lending_enabled: bool = False
    disclosure_version: str
    net_work_earnings_30d: Decimal
    essential_obligations_30d: Decimal
    estimated_monthly_surplus: Decimal
    active_days_30d: int
    daily_income_min: Decimal | None = None
    daily_income_max: Decimal | None = None
    income_variability_spread_pct: Decimal | None = None
    verified_record_pct: Decimal
    affordability_band: str  # surplus_recorded, tight_margin, deficit_or_insufficient
    missing_evidence: list[str] = Field(default_factory=list)
    transparent_assumptions: list[str] = Field(default_factory=list)
    prohibited_inputs_note: str
    partner_decision_attribution: str


class PartnerApplicationRequest(BaseModel):
    product_type: str = Field(default="credit_readiness", pattern=r"^(credit_readiness|working_capital|two_wheeler_repair)$")
    partner_name: str = Field(default="Sandbox Regulated NBFC (Simulated)", min_length=3, max_length=80)
    requested_amount: PositiveMoney
    currency: CurrencyCode = "INR"
    passport_id: uuid.UUID | None = None
    separate_consent_confirmed: bool
    disclosure_acknowledged: bool


class PartnerApplicationOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    product_type: str
    partner_name: str
    provider_mode: str
    consent_record_id: uuid.UUID | None = None
    passport_id: uuid.UUID | None = None
    requested_amount: Decimal
    currency: str
    disclosure_version: str
    status: str
    partner_attribution_note: str
    affordability_snapshot_json: dict
    created_at: datetime
    withdrawn_at: datetime | None = None
