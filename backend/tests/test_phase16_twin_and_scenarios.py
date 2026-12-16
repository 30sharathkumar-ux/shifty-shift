"""Phase 16 tests: Enhanced Digital Twin, What-If Replay, Stress Tests & Non-Mutation."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from sqlalchemy import func, select

from app.models.ledger import CanonicalTransaction
from app.models.tables import Earning, Expense, Obligation
from app.schemas.intelligence import DigitalTwinRequest, WhatIfScenarioRequest
from app.services.digital_twin import (
    TwinEarningPoint,
    TwinExpensePoint,
    simulate_digital_twin,
)
from app.services.financial_engine import DetailedObligationInput, ReserveInput
from app.services.forecasting import PendingSettlementPoint
from app.services.income_shock import DailyEarningPoint, ShockObligationPoint, evaluate_income_shock
from app.services.scenarios import run_what_if_calculation
from test_ledger_contracts import API, setup_worker


def test_digital_twin_no_income_negative_cash_and_pending_settlements():
    today = date(2026, 12, 14)
    earnings = [
        TwinEarningPoint(earned_date=today - timedelta(days=d), net_of_deductions=Decimal("900.00"), currency="INR")
        for d in range(1, 8)
    ]
    expenses = [
        TwinExpensePoint(spent_date=today - timedelta(days=1), category="Fuel", amount=Decimal("700.00"), expense_type="work_related", currency="INR")
    ]
    obligations = [
        DetailedObligationInput(
            title="Bike EMI",
            category="emi",
            amount=Decimal("3500.00"),
            currency="INR",
            due_date=today + timedelta(days=3),
            is_essential=True,
            status="upcoming",
        )
    ]
    settlements = [
        PendingSettlementPoint(
            due_date=today + timedelta(days=2),
            remaining_expected=Decimal("600.00"),
            currency="INR",
        )
    ]

    req = DigitalTwinRequest(
        opening_available_cash=Decimal("1000.00"),
        horizon_days=14,
        demand_drop_pct=Decimal("100.00"),  # No-income stress test
        payout_delay_days=4,  # shifts settlement from day 3 -> day 7
        repair_expense=Decimal("500.00"),
        repair_day=2,
    )
    twin = simulate_digital_twin(
        worker_id=uuid.uuid4(),
        request=req,
        earnings=earnings,
        expenses=expenses,
        obligations=obligations,
        pending_settlements=settlements,
        protection_reserve_available=Decimal("400.00"),
        as_of_date=today,
    )

    assert twin.is_hypothetical is True
    assert twin.total_pending_settlements == Decimal("600.00")
    assert twin.total_projected_inflows == Decimal("600.00")  # only the pending settlement, 0 shift income
    assert twin.total_projected_work_costs == Decimal("0.00")
    assert twin.first_shortfall_date is not None
    assert twin.lowest_expected_balance < Decimal("0.00")
    assert twin.protection_status == "shortfall_risk"
    assert any("never recommends extra hours" in a for a in twin.assumptions)
    # Settlement shifted by 4 days: due today+2 (day 3) + 4 = day 7 (index 6)
    assert twin.timeline[6].pending_settlement_inflow == Decimal("600.00")


def test_digital_twin_missing_obligations_warning_and_reserve_backstop():
    today = date(2026, 12, 14)
    earnings = [
        TwinEarningPoint(earned_date=today - timedelta(days=d), net_of_deductions=Decimal("400.00"), currency="INR")
        for d in range(1, 5)
    ]
    req = DigitalTwinRequest(
        opening_available_cash=Decimal("500.00"),
        horizon_days=10,
        demand_drop_pct=Decimal("100.00"),
        repair_expense=Decimal("1000.00"),
        repair_day=2,
    )
    twin = simulate_digital_twin(
        worker_id=uuid.uuid4(),
        request=req,
        earnings=earnings,
        expenses=[],
        obligations=[],
        protection_reserve_available=Decimal("2000.00"),
        as_of_date=today,
    )
    assert twin.total_scheduled_obligations == Decimal("0.00")
    assert twin.protection_status == "reserve_backstop"
    assert any("No scheduled obligations" in w for w in twin.warnings)


def test_what_if_reduced_demand_and_no_harmful_work_guidance():
    today = date(2026, 12, 14)
    req = WhatIfScenarioRequest(
        scenario_type="reduced_demand",
        available_cash=Decimal("2000.00"),
        baseline_expected_income=Decimal("4000.00"),
        pending_settlements_amount=Decimal("500.00"),
        demand_drop_pct=Decimal("50.00"),
        delayed_payout_amount=Decimal("500.00"),
        unexpected_expense=Decimal("1200.00"),
        period_days=7,
    )
    out = run_what_if_calculation(
        worker_id=uuid.uuid4(),
        request=req,
        obligations=[
            DetailedObligationInput(
                title="Rent",
                category="rent",
                amount=Decimal("3000.00"),
                currency="INR",
                due_date=today + timedelta(days=3),
                is_essential=True,
                status="upcoming",
            )
        ],
        reserves=[ReserveInput(target_amount=Decimal("1000.00"), currency="INR", goal_name="Buffer")],
        as_of_date=today,
    )
    assert out.is_hypothetical is True
    assert out.scenario_income == Decimal("2000.00")  # 4000 * 0.5 + 500 - 500
    assert out.scenario_is_shortfall is True
    assert out.protection_status == "shortfall_risk"
    assert any("never suggests extra hours" in a for a in out.assumptions)


def test_income_shock_protection_status_with_reserves():
    today = date(2026, 12, 14)
    earnings = [
        DailyEarningPoint(earned_date=today - timedelta(days=d), net_of_deductions_amount=Decimal("1000.00"), currency="INR")
        for d in range(8, 22)
    ] + [
        DailyEarningPoint(earned_date=today - timedelta(days=d), net_of_deductions_amount=Decimal("500.00"), currency="INR")
        for d in range(0, 5)
    ]
    obs = [
        ShockObligationPoint(
            id=uuid.uuid4(),
            title="Rent",
            category="rent",
            amount=Decimal("3000.00"),
            currency="INR",
            due_date=today + timedelta(days=4),
            is_essential=True,
            status="upcoming",
        )
    ]
    covered = evaluate_income_shock(
        worker_id=uuid.uuid4(), earnings=earnings, obligations=obs, as_of_date=today, total_reserve_saved=Decimal("3500.00")
    )
    partial = evaluate_income_shock(
        worker_id=uuid.uuid4(), earnings=earnings, obligations=obs, as_of_date=today, total_reserve_saved=Decimal("1000.00")
    )
    none_buf = evaluate_income_shock(
        worker_id=uuid.uuid4(), earnings=earnings, obligations=obs, as_of_date=today, total_reserve_saved=Decimal("0.00")
    )
    assert covered.protection_status == "reserve_covers_essential"
    assert partial.protection_status == "partial_reserve"
    assert none_buf.protection_status == "no_reserve_buffer"


def test_simulations_do_not_mutate_ledger_and_replay_is_deterministic(client, db_session):
    profiles = client.post(f"{API}/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}
    other_headers, _, _ = setup_worker(client, "phase16-other")

    counts_before = (
        db_session.scalar(select(func.count()).select_from(Earning)),
        db_session.scalar(select(func.count()).select_from(Expense)),
        db_session.scalar(select(func.count()).select_from(CanonicalTransaction)),
        db_session.scalar(select(func.count()).select_from(Obligation)),
    )

    sim = client.post(
        f"{API}/scenarios/simulate",
        headers=headers,
        json={
            "scenario_type": "reduced_demand",
            "available_cash": "4500.00",
            "baseline_expected_income": "3000.00",
            "demand_drop_pct": "40.00",
            "days_off": 1,
            "unexpected_expense": "500.00",
            "period_days": 7,
            "persist_run": True,
        },
    )
    assert sim.status_code == 200, sim.text
    sim_data = sim.json()
    run_id = sim_data["run_id"]
    assert run_id is not None

    replay = client.post(f"{API}/scenarios/runs/{run_id}/replay", headers=headers)
    assert replay.status_code == 200, replay.text
    rep_data = replay.json()
    assert rep_data["scenario_income"] == sim_data["scenario_income"]
    assert rep_data["scenario_projected_discretionary"] == sim_data["scenario_projected_discretionary"]
    assert rep_data["scenario_shortfall"] == sim_data["scenario_shortfall"]
    assert rep_data["net_impact_delta"] == sim_data["net_impact_delta"]

    # Cross-worker replay blocked
    assert client.post(f"{API}/scenarios/runs/{run_id}/replay", headers=other_headers).status_code == 404

    twin_resp = client.post(
        f"{API}/digital-twin/simulate",
        headers=headers,
        json={"opening_available_cash": "4500.00", "demand_drop_pct": "50.00", "horizon_days": 30},
    )
    assert twin_resp.status_code == 200, twin_resp.text
    assert twin_resp.json()["is_hypothetical"] is True
    assert "total_projected_net_earnings" in twin_resp.json()

    counts_after = (
        db_session.scalar(select(func.count()).select_from(Earning)),
        db_session.scalar(select(func.count()).select_from(Expense)),
        db_session.scalar(select(func.count()).select_from(CanonicalTransaction)),
        db_session.scalar(select(func.count()).select_from(Obligation)),
    )
    assert counts_before == counts_after
