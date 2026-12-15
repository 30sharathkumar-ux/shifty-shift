"""Exercise the fictional read boundary, exact arithmetic and fallback."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.api.routes import opportunities as route
from app.integrations.opportunities import SimulatedOpportunityProvider
from app.schemas.opportunities import Incentive
from app.services import opportunities, profitability
from test_ledger_contracts import API, setup_worker
from test_profitability import ledger_entry, payload, write, SESSIONS

PATH = API + "/opportunities"
NOW = datetime(2026, 12, 14, 10, 30, tzinfo=timezone.utc)


def test_simulated_higher_gross_lower_net_hourly_and_stale(client, monkeypatch):
    headers, _, _ = setup_worker(client)
    monkeypatch.setattr(route, "utcnow", lambda: NOW)
    response = client.get(PATH, headers=headers, params={"view": "simulation"})
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    result = response.json()
    assert result["view"] == "simulation" and result["authorized_offers_available"] is False
    assert result["history"] is None
    rows = {item["terms"]["id"]: item for item in result["offers"]}
    assert all(item["source"]["kind"] == "simulated" for item in rows.values())
    a, b = rows["higher-gross"]["projection"], rows["lower-gross"]["projection"]
    assert (a["gross"], a["net"], a["net_per_hour"], a["total_minutes"]) == ("900.00", "690.00", "276.00", 150)
    assert (b["gross"], b["net"], b["net_per_hour"], b["total_minutes"]) == ("750.00", "660.00", "440.00", 90)
    assert a["basis"] == "known_pay_only" and a["reasons"] == ["conditional_incentive_excluded"]
    assert rows["incomplete"]["projection"]["reasons"] == ["work_costs_unknown", "waiting_time_unknown"]
    assert rows["incomplete"]["projection"]["net_per_hour"] is None
    assert rows["expired"]["freshness"] == "expired"
    assert rows["expired"]["terms"]["expires_at"] < rows["higher-gross"]["terms"]["expires_at"]
    assert rows["expired"]["projection"]["net_per_hour"] is None
    assert rows["switch-restricted"]["projection"]["reasons"] == ["switching_restricted"]
    assert rows["switch-restricted"]["projection"]["net"] is None
    excluded = rows["unsafe-conditions"]
    assert excluded["terms"]["base_gross"] is None and excluded["projection"]["net_per_hour"] is None
    assert excluded["projection"]["reasons"] == ["conditions_unsafe"]
    assert client.get(PATH, headers=headers, params={"view": "simulation"}).json() == result
    assert client.get(PATH, headers=headers, params={"view": "authorized"}).status_code == 422
    assert client.get(PATH, headers=headers, params={"latitude": "10"}).status_code == 422
    assert client.post(PATH, headers=headers, json={"action": "accept"}).status_code == 405
    assert client.get(PATH).status_code == 401


def test_history_has_only_current_workers_records(client, monkeypatch):
    monkeypatch.setattr(profitability, "utcnow", lambda: NOW)
    headers, source, _ = setup_worker(client)
    other, _, _ = setup_worker(client, "opportunity-other")
    earning = ledger_entry(client, headers, "earnings", "2026-12-10", "200.01", source_id=source["id"])
    write(client, headers, SESSIONS, payload(source, day="2026-12-10", earning_ids=[earning]))
    monkeypatch.setattr(route, "utcnow", lambda: NOW)
    first = client.get(PATH, headers=headers).json()
    assert first["view"] == "history" and first["fallback"] is None
    assert not first["offers"] and not first["authorized_offers_available"]
    assert first["history"]["kind"] == "historical_recorded"
    assert first["history"]["end_date"] == "2026-12-14"
    row, = first["history"]["platforms"]
    assert row["source_id"] == source["id"] and row["activity"]["net_per_hour"] == "100.01"
    second = client.get(PATH, headers=other).json()
    assert [item["activity"]["net_per_hour"] for item in second["history"]["platforms"]] == [None]


@pytest.mark.parametrize("conditions", ["unsafe_speed", "excessive_hours", "hazardous", "unknown"])
def test_unacceptable_conditions_do_not_expose_earning_projections(conditions):
    terms = SimulatedOpportunityProvider().offers(NOW)[0].model_copy(update={"conditions": conditions})
    freshness, projection = opportunities.evaluate(terms, NOW)
    assert freshness == "current"
    assert projection.gross is None and projection.net is None and projection.net_per_hour is None


def test_offer_boundary_and_guaranteed_incentives_are_exact():
    terms = SimulatedOpportunityProvider().offers(NOW)[1]
    assert opportunities.evaluate(terms, terms.expires_at)[0] == "expired"
    assert opportunities.evaluate(terms, terms.listed_at - timedelta(microseconds=1))[0] == "not_yet_current"
    assert opportunities.evaluate(terms, terms.listed_at)[0] == "current"
    change = {"incentive": Incentive(amount=Decimal("0.01"), eligibility="guaranteed"), "waiting_minutes": None}
    _, projection = opportunities.evaluate(terms.model_copy(update=change), NOW)
    assert projection.net == Decimal("660.01") and projection.net_per_hour is None
    assert "waiting_time_unknown" in projection.reasons
    _, projection = opportunities.evaluate(terms.model_copy(update={"switching_cost": None}), NOW)
    assert projection.net is None and "switching_cost_unknown" in projection.reasons
    ineligible = Incentive(amount=Decimal("50.00"), eligibility="not_eligible")
    _, projection = opportunities.evaluate(terms.model_copy(update={"incentive": ineligible}), NOW)
    assert projection.gross == Decimal("750.00")
    assert projection.reasons == ["ineligible_incentive_excluded"]
