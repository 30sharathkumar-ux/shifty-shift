"""Provider-neutral read contract and fictional simulator for local demos."""

from collections.abc import Sequence
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Protocol

from app.schemas.opportunities import Incentive, OfferTerms, OpportunitySource


class OpportunityProvider(Protocol):
    """A read adapter constructed within the service's authorization boundary."""

    @property
    def source(self) -> OpportunitySource: ...

    def offers(self, as_of: datetime) -> Sequence[OfferTerms]: ...


class SimulatedOpportunityProvider:
    @property
    def source(self) -> OpportunitySource:
        return OpportunitySource(id="fictional-simulator", label="ShiftShield fictional simulator", kind="simulated")

    def offers(self, as_of: datetime) -> Sequence[OfferTerms]:
        start = as_of.replace(minute=0, second=0, microsecond=0)
        end = start + timedelta(hours=1)
        long_wait = OfferTerms(
            id="higher-gross", title="Fictional route A", listed_at=start, expires_at=end,
            base_gross=Decimal("900.00"), incentive=Incentive(amount=Decimal("100.00"), eligibility="conditional"),
            work_cost=Decimal("180.00"), switching_cost=Decimal("30.00"),
            work_minutes=90, waiting_minutes=45, switching_minutes=15, switching="eligible", conditions="ordinary",
        )
        short_wait = OfferTerms(
            id="lower-gross", title="Fictional route B", listed_at=start, expires_at=end,
            base_gross=Decimal("750.00"), work_cost=Decimal("90.00"), switching_cost=Decimal("0.00"),
            work_minutes=75, waiting_minutes=10, switching_minutes=5, switching="eligible", conditions="ordinary",
        )
        missing = short_wait.model_copy(update={
            "id": "incomplete", "title": "Fictional route with missing costs and wait",
            "work_cost": None, "waiting_minutes": None,
        })
        previous = short_wait.model_copy(update={
            "id": "expired", "title": "Expired fictional route", "listed_at": start - timedelta(hours=1),
            "expires_at": start,
        })
        restricted = short_wait.model_copy(update={
            "id": "switch-restricted", "title": "Fictional route with a switching restriction",
            "switching": "restricted",
        })
        excluded = short_wait.model_copy(update={
            "id": "unsafe-conditions", "title": "Fictional route excluded for unsafe conditions",
            "conditions": "hazardous",
        })
        return (long_wait, short_wait, missing, previous, restricted, excluded)
