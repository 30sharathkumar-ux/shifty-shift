"""Read-only opportunity data and projected economics."""

from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, Field, model_validator

from app.schemas.bank import StrictModel
from app.schemas.common import NonNegativeMoney
from app.schemas.ledger import Instant
from app.schemas.profitability import PlatformResult

View = Literal["simulation", "history"]
Freshness = Literal["current", "expired", "not_yet_current"]
Reason = Literal[
    "expired", "not_yet_current", "conditions_unsafe", "conditions_unknown",
    "switching_restricted", "switching_unknown", "gross_unknown", "work_costs_unknown",
    "switching_cost_unknown", "work_time_unknown", "waiting_time_unknown", "switching_time_unknown",
    "conditional_incentive_excluded", "ineligible_incentive_excluded", "guaranteed_incentive_unknown",
]
Minutes = Annotated[int, Field(ge=0, le=1440, strict=True)]
WorkMinutes = Annotated[int, Field(gt=0, le=1440, strict=True)]


class OpportunitySource(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9-]{1,40}$")
    label: str = Field(min_length=1, max_length=80)
    kind: Literal["simulated", "authorized_offer"]


class Incentive(StrictModel):
    amount: NonNegativeMoney | None
    eligibility: Literal["guaranteed", "conditional", "not_eligible"]


class OfferTerms(StrictModel):
    id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    title: str = Field(min_length=1, max_length=80)
    listed_at: AwareDatetime
    expires_at: AwareDatetime
    currency: Literal["INR"] = "INR"
    base_gross: NonNegativeMoney | None
    incentive: Incentive | None = None
    work_cost: NonNegativeMoney | None
    switching_cost: NonNegativeMoney | None
    work_minutes: WorkMinutes | None
    waiting_minutes: Minutes | None
    switching_minutes: Minutes | None
    switching: Literal["eligible", "restricted", "unknown"]
    conditions: Literal["ordinary", "hazardous", "unsafe_speed", "excessive_hours", "unknown"]

    @model_validator(mode="after")
    def ordered_timestamps(self):
        if self.expires_at <= self.listed_at:
            raise ValueError("Offer expiry must follow the listing time")
        return self


class OfferProjection(StrictModel):
    basis: Literal["stated_pay", "known_pay_only"]
    gross: Decimal | None
    total_minutes: int | None
    net: Decimal | None
    net_per_hour: Decimal | None
    reasons: list[Reason]


class Opportunity(StrictModel):
    source: OpportunitySource
    terms: OfferTerms
    freshness: Freshness
    projection: OfferProjection


class History(StrictModel):
    start_date: date
    end_date: date
    currency: Literal["INR"] = "INR"
    kind: Literal["historical_recorded"] = "historical_recorded"
    unallocated_operating_costs: Decimal
    platforms: list[PlatformResult]


class Feed(StrictModel):
    as_of: Instant
    view: View
    authorized_offers_available: bool
    simulation_available: bool
    fallback: Literal["simulation_unavailable"] | None = None
    offers: list[Opportunity] = Field(default_factory=list)
    history: History | None = None
