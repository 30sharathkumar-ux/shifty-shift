"""Schemas for Phase 21 Persistent Grievance Cases and Trust Dashboard."""

from datetime import datetime
import uuid

from pydantic import BaseModel, Field


class GrievanceCaseCreate(BaseModel):
    category: str = Field(
        pattern=r"^(scam_report|unauthorized_debit|payout_delay|settlement_discrepancy|insurance_claim|other)$"
    )
    subject: str = Field(min_length=3, max_length=160)
    responsible_institution: str = Field(min_length=2, max_length=120)
    linked_transaction_id: uuid.UUID | None = None
    linked_settlement_id: uuid.UUID | None = None
    linked_claim_id: uuid.UUID | None = None
    evidence_ids: list[uuid.UUID] = Field(default_factory=list)


class GrievanceEscalateRequest(BaseModel):
    worker_confirmed: bool
    authorized_channel: str = Field(min_length=4, max_length=120)


class GrievanceVerifyResolutionRequest(BaseModel):
    verified_by_institution: bool
    resolution_note: str = Field(min_length=4, max_length=400)


class GrievanceCaseOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    category: str
    subject: str
    responsible_institution: str
    linked_transaction_id: uuid.UUID | None = None
    linked_settlement_id: uuid.UUID | None = None
    linked_claim_id: uuid.UUID | None = None
    evidence_ids: list[str] = Field(default_factory=list)
    status: str
    external_report_confirmed: bool
    authorized_channel: str | None = None
    resolution_note: str | None = None
    status_history: list[dict] = Field(default_factory=list)
    created_at: datetime


class TrustDashboardOut(BaseModel):
    worker_id: uuid.UUID
    active_consents_count: int
    revoked_consents_count: int
    audit_events_count: int
    scamshield_checks_count: int
    open_cases_count: int
    verified_resolved_cases_count: int
    cases: list[GrievanceCaseOut] = Field(default_factory=list)
    official_escalation_channels: list[str] = Field(default_factory=list)
    trust_controls_note: str
