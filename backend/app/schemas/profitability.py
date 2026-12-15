"""Worker-confirmed sessions and observational, worker-scoped profitability."""

from datetime import date, timedelta
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, StrictBool, model_validator

from app.models.ledger_backfill_v1 import KOLKATA, utc
from app.schemas.bank import StrictModel
from app.schemas.ledger import Instant

IncentiveContext = Literal["unknown", "standard", "time_limited", "target_based", "other"]
Distance = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,5})(\.[0-9]{1,3})?$")]
Band = Literal["00:00–06:00", "06:00–12:00", "12:00–18:00", "18:00–24:00"]


class Confirm(StrictModel):
    confirmed: StrictBool

    @model_validator(mode="after")
    def require_confirmation(self):
        if not self.confirmed:
            raise ValueError("Confirm the session before saving")
        return self


class SessionInput(Confirm):
    source_id: UUID
    work_date: date
    started_at: AwareDatetime | None = None
    ended_at: AwareDatetime | None = None
    distance_km: Distance | None = None
    costs_reviewed: StrictBool = False
    incentive_context: IncentiveContext = "unknown"
    earning_ids: list[UUID] = Field(default_factory=list, max_length=100)
    expense_ids: list[UUID] = Field(default_factory=list, max_length=100)

    @model_validator(mode="after")
    def validate_session(self):
        if (self.started_at is None) != (self.ended_at is None):
            raise ValueError("Supply both session times or leave both unknown")
        if self.started_at and self.ended_at:
            try:
                first, last = utc(self.started_at), utc(self.ended_at)
                start_day = first.astimezone(KOLKATA).date()
            except OverflowError as exc:
                raise ValueError("Session timestamp is out of range") from exc
            if start_day != self.work_date or not timedelta(0) < last - first <= timedelta(days=1):
                raise ValueError("Use a positive duration of up to 24 hours starting on the India work date")
        ids = self.earning_ids + self.expense_ids
        if len(set(ids)) != len(ids):
            raise ValueError("Assign each ledger item only once")
        return self


class SessionUpdate(SessionInput):
    version: int = Field(ge=1, strict=True)


class SessionVoid(Confirm):
    version: int = Field(ge=1, strict=True)


class Entry(StrictModel):
    id: UUID
    economic_type: Literal["earning", "expense"]
    amount: Decimal
    category: str | None
    status: Literal["posted", "voided"]


class SessionOut(StrictModel):
    id: UUID
    source_id: UUID
    work_date: date
    started_at: Instant | None
    ended_at: Instant | None
    distance_km: Decimal | None
    costs_reviewed: bool
    incentive_context: IncentiveContext
    entries: list[Entry]
    version: int
    voided_at: Instant | None


class Observations(StrictModel):
    gross_earned: Decimal | None
    incentives: Decimal | None
    platform_deductions: Decimal | None
    assigned_operating_costs: Decimal | None
    net_after_assigned_costs: Decimal | None
    sessions: int
    dates: int
    sessions_with_earnings: int
    sessions_with_hours: int
    sessions_with_distance: int
    sessions_with_reviewed_costs: int
    recorded_hours: Decimal | None
    recorded_distance_km: Decimal | None
    net_per_hour: Decimal | None
    net_per_km: Decimal | None
    minimum_session_net_per_hour: Decimal | None
    maximum_session_net_per_hour: Decimal | None
    incentive_contexts: list[IncentiveContext]
    payout_delay_samples: int
    median_days_after_due: Decimal | None


class PlatformResult(StrictModel):
    source_id: UUID
    source_name: str
    unassigned_gross: Decimal
    unassigned_earnings: int
    activity: Observations


class Window(StrictModel):
    work_date: date
    time_band: Band
    incentive_context: IncentiveContext
    recorded_incentives: bool


class Comparison(StrictModel):
    sample: Literal["insufficient", "matched_observations"]
    windows: list[Window]
    matched_dates: int
    platforms: list[PlatformResult]


class Report(StrictModel):
    start_date: date
    end_date: date
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    currency: Literal["INR"] = "INR"
    unallocated_operating_costs: Decimal
    unallocated_cost_records: int
    platforms: list[PlatformResult]
    comparison: Comparison | None
