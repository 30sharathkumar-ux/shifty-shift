"""Unit and API tests for Phase 3: Income Shock Radar & What-If Simulator."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from app.schemas.intelligence import WhatIfScenarioRequest
from app.services.financial_engine import DetailedObligationInput, ReserveInput
from app.services.income_shock import DailyEarningPoint, ShockObligationPoint, evaluate_income_shock
from app.services.scenarios import run_what_if_calculation


def test_income_shock_insufficient_data_produces_no_alert():
    today = date(2026, 12, 12)
    earnings = [
        DailyEarningPoint(earned_date=today - timedelta(days=1), net_of_deductions_amount=Decimal("500.00"), currency="INR"),
        DailyEarningPoint(earned_date=today - timedelta(days=10), net_of_deductions_amount=Decimal("1000.00"), currency="INR"),
    ]
    res = evaluate_income_shock(
        worker_id=uuid.uuid4(),
        earnings=earnings,
        obligations=[],
        as_of_date=today,
    )
    assert res.data_sufficient is False
    assert res.alert_triggered is False
    assert res.status == "insufficient_data"
    assert res.percentage_change is None


def test_income_shock_stable_and_drop_cases():
    today = date(2026, 12, 12)
    baseline = [
        DailyEarningPoint(
            earned_date=today - timedelta(days=d),
            net_of_deductions_amount=Decimal("1000.00"),
            currency="INR",
        )
        for d in (8, 10, 12, 14, 16, 18)
    ]
    stable_recent = [
        DailyEarningPoint(
            earned_date=today - timedelta(days=d),
            net_of_deductions_amount=Decimal("950.00"),
            currency="INR",
        )
        for d in (0, 2, 4)
    ]
    stable = evaluate_income_shock(
        worker_id=uuid.uuid4(),
        earnings=baseline + stable_recent,
        obligations=[],
        as_of_date=today,
    )
    assert stable.data_sufficient is True
    assert stable.alert_triggered is False
    assert stable.status == "stable"
    assert stable.percentage_change == Decimal("-5.00")

    shock_recent = [
        DailyEarningPoint(
            earned_date=today - timedelta(days=d),
            net_of_deductions_amount=Decimal("650.00"),
            currency="INR",
        )
        for d in (0, 2, 4)
    ]
    ob_id = uuid.uuid4()
    shock = evaluate_income_shock(
        worker_id=uuid.uuid4(),
        earnings=baseline + shock_recent,
        obligations=[
            ShockObligationPoint(
                id=ob_id,
                title="Room Rent",
                category="rent",
                amount=Decimal("3800.00"),
                currency="INR",
                due_date=today + timedelta(days=4),
                is_essential=True,
                status="upcoming",
            )
        ],
        as_of_date=today,
    )
    assert shock.data_sufficient is True
    assert shock.alert_triggered is True
    assert shock.status == "alert_triggered"
    assert shock.percentage_change == Decimal("-35.00")
    assert shock.severity == "high"
    assert len(shock.affected_obligations) == 1
    assert shock.upcoming_essential_total == Decimal("3800.00")


def test_what_if_blueprint_example_and_shortfall_modifiers():
    today = date(2026, 12, 12)
    obligations = [
        DetailedObligationInput(
            title="Rent",
            category="rent",
            amount=Decimal("3800.00"),
            currency="INR",
            due_date=today + timedelta(days=3),
            is_essential=True,
            status="upcoming",
        ),
        DetailedObligationInput(
            title="Vehicle EMI",
            category="emi",
            amount=Decimal("1400.00"),
            currency="INR",
            due_date=today + timedelta(days=5),
            is_essential=True,
            status="upcoming",
        ),
    ]
    reserves = [ReserveInput(target_amount=Decimal("1000.00"), currency="INR")]

    # Blueprint Section 17 exact 35% drop example
    req = WhatIfScenarioRequest(
        scenario_type="income_drop",
        available_cash=Decimal("4500.00"),
        baseline_expected_income=Decimal("3000.00"),
        period_days=7,
        income_drop_pct=Decimal("35.00"),
    )
    res = run_what_if_calculation(
        worker_id=uuid.uuid4(),
        request=req,
        obligations=obligations,
        reserves=reserves,
        as_of_date=today,
    )
    assert res.baseline_projected_discretionary == Decimal("1300.00")
    assert res.scenario_income == Decimal("1950.00")
    assert res.scenario_projected_discretionary == Decimal("250.00")
    assert res.net_impact_delta == Decimal("-1050.00")
    assert res.scenario_is_shortfall is False

    # Repair + 2 days off pushes into shortfall
    stress_req = WhatIfScenarioRequest(
        scenario_type="repair_and_days_off",
        available_cash=Decimal("4500.00"),
        baseline_expected_income=Decimal("3500.00"),
        period_days=7,
        days_off=2,
        unexpected_expense=Decimal("2200.00"),
    )
    stress_res = run_what_if_calculation(
        worker_id=uuid.uuid4(),
        request=stress_req,
        obligations=obligations,
        reserves=reserves,
        as_of_date=today,
    )
    # scenario_income = 3500 * (5/7) = 2500; 4500 + 2500 - (5200 + 2200) - 1000 = -1400
    assert stress_res.scenario_income == Decimal("2500.00")
    assert stress_res.scenario_is_shortfall is True
    assert stress_res.scenario_shortfall == Decimal("1400.00")


def test_phase3_api_demo_profiles_alerts_and_scenarios(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    by_id = {p["worker"]["external_auth_id"]: p for p in profiles}

    ravi_headers = {"Authorization": f"Bearer {by_id['demo-ravi']['access_token']}"}
    meera_headers = {"Authorization": f"Bearer {by_id['demo-meera']['access_token']}"}
    arjun_headers = {"Authorization": f"Bearer {by_id['demo-arjun']['access_token']}"}

    # Ravi -> alert triggered + persisted once
    ravi_shock = client.post("/api/v1/income-shock/analyze", headers=ravi_headers, json={})
    assert ravi_shock.status_code == 200
    ravi_data = ravi_shock.json()
    assert ravi_data["status"] == "alert_triggered"
    assert ravi_data["alert_triggered"] is True
    assert ravi_data["alert_id"] is not None

    # Re-analyzing same window does not duplicate alert
    ravi_shock2 = client.post("/api/v1/income-shock/analyze", headers=ravi_headers, json={})
    assert ravi_shock2.json()["alert_id"] == ravi_data["alert_id"]
    assert len(client.get("/api/v1/income-shock/alerts", headers=ravi_headers).json()) == 1

    # Meera -> stable
    meera_shock = client.post("/api/v1/income-shock/analyze", headers=meera_headers, json={})
    assert meera_shock.status_code == 200
    assert meera_shock.json()["status"] == "stable"
    assert meera_shock.json()["alert_triggered"] is False

    # Arjun -> insufficient data
    arjun_shock = client.post("/api/v1/income-shock/analyze", headers=arjun_headers, json={})
    assert arjun_shock.status_code == 200
    assert arjun_shock.json()["status"] == "insufficient_data"

    # Cross-worker access control on alerts
    dismiss_forbidden = client.patch(
        f"/api/v1/income-shock/alerts/{ravi_data['alert_id']}/dismiss",
        headers=meera_headers,
    )
    assert dismiss_forbidden.status_code == 403

    # Ravi runs and persists What-If scenario
    sim_resp = client.post(
        "/api/v1/scenarios/simulate",
        headers=ravi_headers,
        json={
            "scenario_type": "income_drop",
            "available_cash": "4500.00",
            "baseline_expected_income": "3000.00",
            "period_days": 7,
            "income_drop_pct": "35.00",
            "persist_run": True,
        },
    )
    assert sim_resp.status_code == 200
    sim = sim_resp.json()
    assert sim["run_id"] is not None
    assert Decimal(sim["scenario_projected_discretionary"]) == Decimal("250.00")

    # Scenario history is isolated per worker
    assert len(client.get("/api/v1/scenarios", headers=ravi_headers).json()) == 1
    assert len(client.get("/api/v1/scenarios", headers=meera_headers).json()) == 0
