"""Schemas for Phase 26 Durable Background Jobs & Notification Controls."""

from datetime import date, datetime
import uuid

from pydantic import BaseModel, Field


class NotificationPreferencesIn(BaseModel):
    opted_out: bool = False
    quiet_hours_start: int = Field(default=22, ge=0, le=23)
    quiet_hours_end: int = Field(default=7, ge=0, le=23)
    categories: list[str] = Field(
        default_factory=lambda: ["briefing", "obligations", "runway"],
        max_length=8,
    )
    channel: str = Field(default="in_app", pattern=r"^(in_app|push|none)$")
    daily_limit: int = Field(default=2, ge=0, le=10)
    include_amounts_on_lock_screen: bool = False


class NotificationPreferencesOut(BaseModel):
    worker_id: uuid.UUID
    opted_out: bool
    quiet_hours_start: int
    quiet_hours_end: int
    categories: list[str]
    channel: str
    daily_limit: int
    include_amounts_on_lock_screen: bool
    updated_at: datetime


class WorkerNotificationOut(BaseModel):
    id: uuid.UUID
    worker_id: uuid.UUID
    category: str
    idempotency_key: str
    title: str
    body_preview: str
    channel: str
    status: str
    attempts: int
    scheduled_for: date
    sent_at: datetime | None = None
    created_at: datetime


class SchedulerSweepSummary(BaseModel):
    owner_id: str
    lease_acquired: bool
    workers_checked: int
    sent_count: int
    suppressed_count: int
    skipped_duplicate_count: int
