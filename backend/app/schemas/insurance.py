"""Schemas for Phase 19 Insurance Coverage Inventory and Claim Tracking."""

from datetime import date, datetime
from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.schemas.common import CurrencyCode, PositiveMoney


class InsurancePolicyCreate(BaseModel):
    provider_name: str = Field(min_length=2, max_length=80)
    policy_kind: str = Field(pattern=r"^(platform_employer|government_scheme|authorized_partner)$")
    policy_number_masked: str = Field(min_length=3, max_length=40)
    terms_reference: str = Field(min_length=3, max_length=255)
    official_contact: str = Field(min_length=3, max_length=120)
    effective_from: date
    effective_to: date
    coverage_amount: PositiveMoney
    currency: CurrencyCode = "INR"
    eligibility_note: str = Field(min_length=3, max_length=400)
    exclusions_reference: str = Field(min_length=3, max_length=400)
    source_status: str = Field(default="self_reported", pattern=r"^(verified_partner|self_reported|unverified_benefit)$")
    duplicate_group_key: str = Field(default="accident_cover", min_length=2, max_length=64)


class InsurancePolicyOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    provider_name: str
    policy_kind: str
    policy_number_masked: str
    terms_reference: str
    official_contact: str
    effective_from: date
    effective_to: date
    coverage_amount: Decimal
    currency: str
    eligibility_note: str
    exclusions_reference: str
    source_status: str
    duplicate_group_key: str
    expiry_status: str  # active, expiring_soon, expired
    created_at: datetime


class BenefitDiscoveryItem(BaseModel):
    key: str
    title: str
    category: str
    source_status: str
    eligibility_note: str
    official_channel: str
    auto_enrolled: bool = False


class CoverageInventoryOut(BaseModel):
    worker_id: uuid.UUID
    policies: list[InsurancePolicyOut] = Field(default_factory=list)
    duplicate_coverage_warnings: list[str] = Field(default_factory=list)
    benefit_discovery: list[BenefitDiscoveryItem] = Field(default_factory=list)
    safety_notice: str


class ClaimDraftRequest(BaseModel):
    policy_id: uuid.UUID
    idempotency_key: str = Field(min_length=4, max_length=80)
    incident_date: date
    claim_type: str = Field(min_length=2, max_length=48)
    claimed_amount: PositiveMoney
    currency: CurrencyCode = "INR"
    evidence_ids: list[uuid.UUID] = Field(default_factory=list)
    evidence_consent_confirmed: bool = False
    submit_to_partner: bool = False
    partner_submission_consented: bool = False


class InsuranceClaimOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    policy_id: uuid.UUID
    idempotency_key: str
    incident_date: date
    claim_type: str
    claimed_amount: Decimal
    currency: str
    status: str
    checklist: list[str] = Field(default_factory=list)
    evidence_ids: list[str] = Field(default_factory=list)
    partner_submission_consented: bool
    grievance_ticket_id: str | None = None
    provider_mode: str
    disclaimer: str
    created_at: datetime
