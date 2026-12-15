"""Schemas for ScamShield, Consent management, Audit logs, and Paytm Sandbox adapter."""

from datetime import datetime
from decimal import Decimal
from enum import Enum
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import CurrencyCode, PositiveMoney


class ScamShieldAnalyzeRequest(BaseModel):
    message_text: str = Field(min_length=1, max_length=5000)


class ScamIndicator(BaseModel):
    code: str
    severity: str  # high, medium
    title: str
    explanation: str
    matched_evidence: str | None = None


class ScamShieldAnalyzeResponse(BaseModel):
    assessment_status: str  # high_risk_indicators, suspicious_indicators, no_known_indicators_found
    is_guaranteed_safe: bool = False  # Always False; text analysis never guarantees safety
    indicators: list[ScamIndicator] = Field(default_factory=list)
    recommended_steps: list[str] = Field(default_factory=list)
    official_reporting_guidance: list[str] = Field(default_factory=list)
    disclaimer: str


class ConsentRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    data_source: str
    purpose: str
    data_categories: list
    consent_status: str
    granted_at: datetime
    revoked_at: datetime | None = None


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    worker_id: uuid.UUID
    actor_type: str
    event_type: str
    resource_type: str
    resource_id: str | None = None
    event_metadata: dict
    created_at: datetime


class PayoutTransactionState(str, Enum):
    DRAFT = "draft"
    AWAITING_APPROVAL = "awaiting_approval"
    INITIATED = "initiated"
    SUCCESS = "success"
    FAILED = "failed"
    REVERSED = "reversed"
    UNKNOWN = "unknown"


class SamplePartnerIncentive(BaseModel):
    incentive_id: str
    partner_name: str
    title: str
    amount: Decimal
    currency: str
    approval_status: str
    is_sandbox: bool = True
    label: str = "Demo simulation / Sandbox event"


class PayoutCreateRequest(BaseModel):
    incentive_id: str = Field(min_length=1, max_length=64)
    amount: PositiveMoney
    currency: CurrencyCode = "INR"
    user_confirmed: bool = False
    simulate_failure: bool = False


class PayoutStatusResponse(BaseModel):
    provider_reference: str
    worker_id: uuid.UUID
    incentive_id: str
    amount: Decimal
    currency: str
    state: PayoutTransactionState
    state_history: list[PayoutTransactionState] = Field(default_factory=list)
    provider_mode: str  # mock_sandbox
    is_sandbox: bool = True
    disclaimer: str
    created_at: datetime


class GrievanceCreateRequest(BaseModel):
    category: str = Field(
        default="payout_delay",
        pattern="^(payout_delay|scam_report|fee_dispute|unauthorized_debit|other)$",
    )
    subject: str = Field(min_length=3, max_length=140)
    description: str = Field(min_length=3, max_length=1000)
    disputed_amount: Decimal | None = Field(default=None, ge=Decimal("0.00"))
    provider_reference: str | None = Field(default=None, max_length=80)


class SettlementDraftEvidence(BaseModel):
    earning_id: uuid.UUID
    receipt_ids: list[uuid.UUID]
    reversal_ids: list[uuid.UUID]


class GrievanceTicketOut(BaseModel):
    ticket_id: str
    worker_id: uuid.UUID
    category: str
    subject: str
    description: str
    disputed_amount: Decimal | None = None
    provider_reference: str | None = None
    status: str  # open_under_review, escalated_npci_1930, resolved
    sla_window: str
    next_steps: list[str] = Field(default_factory=list)
    created_at: datetime
    settlement_id: uuid.UUID | None = None
    next_authorized_contact: str | None = None
    settlement_evidence: SettlementDraftEvidence | None = None


class BFSIBundlePillar(BaseModel):
    key: str  # payments, credit_readiness, insurance_protection, savings
    title: str
    status_badge: str
    primary_metric: str
    summary: str
    action_hint: str


class GigWorkerBFSIBundleResponse(BaseModel):
    worker_id: uuid.UUID
    worker_name: str
    segment: str = "Gig & Platform Workers"
    currency: str = "INR"
    trust_score_summary: str
    open_grievances_count: int = 0
    pillars: list[BFSIBundlePillar] = Field(default_factory=list)
    disclaimer: str

