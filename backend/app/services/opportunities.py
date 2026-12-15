"""Deterministic projections. The only registered offer source is fictional."""

from datetime import datetime, timedelta
from decimal import Decimal

from app.integrations.opportunities import OpportunityProvider, SimulatedOpportunityProvider
from app.models.ledger_backfill_v1 import KOLKATA, ZERO
from app.schemas import opportunities as wire
from app.services import profitability
from app.services.financial_engine import quantize_money


def evaluate(terms: wire.OfferTerms, as_of: datetime) -> tuple[wire.Freshness, wire.OfferProjection]:
    if as_of >= terms.expires_at:
        freshness = "expired"
    elif as_of < terms.listed_at:
        freshness = "not_yet_current"
    else:
        freshness = "current"

    blockers = []
    if freshness != "current":
        blockers.append(freshness)
    if terms.conditions != "ordinary":
        blockers.append("conditions_unknown" if terms.conditions == "unknown" else "conditions_unsafe")
    if terms.switching != "eligible":
        blockers.append("switching_restricted" if terms.switching == "restricted" else "switching_unknown")

    incentive = terms.incentive
    reasons = []
    basis = "stated_pay"
    guaranteed = ZERO
    if incentive and incentive.eligibility == "guaranteed":
        guaranteed = incentive.amount
        if guaranteed is None:
            reasons.append("guaranteed_incentive_unknown")
    elif incentive:
        basis = "known_pay_only"
        reasons.append("ineligible_incentive_excluded" if incentive.eligibility == "not_eligible"
                       else "conditional_incentive_excluded")

    missing = [
        reason for value, reason in (
            (terms.base_gross, "gross_unknown"), (terms.work_cost, "work_costs_unknown"),
            (terms.switching_cost, "switching_cost_unknown"), (terms.work_minutes, "work_time_unknown"),
            (terms.waiting_minutes, "waiting_time_unknown"), (terms.switching_minutes, "switching_time_unknown"),
        ) if value is None
    ]
    times = (terms.work_minutes, terms.waiting_minutes, terms.switching_minutes)
    ordinary = terms.conditions == "ordinary"
    minutes = sum(value for value in times if value is not None) if ordinary and None not in times else None
    gross = terms.base_gross + guaranteed if ordinary and terms.base_gross is not None and guaranteed is not None else None
    net = None
    if not blockers and gross is not None and terms.work_cost is not None and terms.switching_cost is not None:
        net = gross - terms.work_cost - terms.switching_cost
    rate = net * Decimal(60) / Decimal(minutes) if net is not None and minutes and minutes > 0 else None
    return freshness, wire.OfferProjection(
        basis=basis, gross=quantize_money(gross) if gross is not None else None, total_minutes=minutes,
        net=quantize_money(net) if net is not None else None,
        net_per_hour=quantize_money(rate) if rate is not None else None,
        reasons=blockers + missing + reasons,
    )


def read(provider: OpportunityProvider, as_of: datetime) -> list[wire.Opportunity]:
    source = provider.source
    offers = []
    for terms in provider.offers(as_of):
        freshness, projection = evaluate(terms, as_of)
        if terms.conditions != "ordinary":
            terms = terms.model_copy(update=dict(base_gross=None, incentive=None, work_cost=None,
                switching_cost=None, work_minutes=None, waiting_minutes=None, switching_minutes=None))
        offers.append(wire.Opportunity(source=source, terms=terms, freshness=freshness, projection=projection))
    return offers


def feed(db, worker, as_of, view, *, simulation_available):
    if view == "simulation" and simulation_available:
        return wire.Feed(as_of=as_of, view="simulation", authorized_offers_available=False,
                         simulation_available=True, offers=read(SimulatedOpportunityProvider(), as_of))

    end = as_of.astimezone(KOLKATA).date()
    start = end - timedelta(days=29)
    report = profitability.report(db, worker, start, end)
    return wire.Feed(as_of=as_of, view="history", authorized_offers_available=False,
        simulation_available=simulation_available,
        fallback="simulation_unavailable" if view == "simulation" else None,
        history=wire.History(start_date=start, end_date=end, platforms=report.platforms,
                             unallocated_operating_costs=report.unallocated_operating_costs),
    )
