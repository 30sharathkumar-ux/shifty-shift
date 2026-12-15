"""Tests for Step 1: 30-day Digital Twin, Exponential Smoothing, and Daily Briefing."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from app.schemas.intelligence import DigitalTwinRequest
from app.services.digital_twin import (
    TwinEarningPoint,
    TwinExpensePoint,
    forecast_income_band,
    simulate_digital_twin,
)
from app.services.financial_engine import DetailedObligationInput


def test_exponential_smoothing_income_band_and_backtest():
    today = date(2026, 12, 13)
    earnings = [
        TwinEarningPoint(earned_date=today - timedelta(days=d), net_of_deductions=Decimal(amt), currency="INR")
        for d, amt in [(12, "1000"), (10, "1050"), (8, "950"), (6, "900"), (4, "700"), (2, "650")]
    ]
    expenses = [
        TwinExpensePoint(spent_date=today - timedelta(days=4), category="Fuel", amount=Decimal("300"), expense_type="work_related", currency="INR"),
        TwinExpensePoint(spent_date=today - timedelta(days=2), category="Fuel", amount=Decimal("300"), expense_type="work_related", currency="INR"),
    ]
    forecast, fuel_base, _other = forecast_income_band(earnings=earnings, expenses=expenses)
    assert forecast.method == "exponential_smoothing"
    assert forecast.daily_low <= forecast.daily_expected <= forecast.daily_high
    assert forecast.backtest_mape_pct is not None
    assert fuel_base == Decimal("100.00")  # 600 fuel / 6 active days


def test_digital_twin_30_day_timeline_with_shocks_and_obligations():
    today = date(2026, 12, 13)
    earnings = [
        TwinEarningPoint(earned_date=today - timedelta(days=d), net_of_deductions=Decimal("800"), currency="INR")
        for d in range(1, 7)
    ]
    expenses = [
        TwinExpensePoint(spent_date=today - timedelta(days=1), category="Petrol", amount=Decimal("1200"), expense_type="work_related", currency="INR")
    ]
    obligations = [
        DetailedObligationInput(
            title="Room Rent",
            category="rent",
            amount=Decimal("6000.00"),
            currency="INR",
            due_date=today + timedelta(days=4),
            is_essential=True,
            status="upcoming",
        )
    ]

    req = DigitalTwinRequest(
        opening_available_cash=Decimal("2000.00"),
        horizon_days=30,
        fuel_cost_change_pct=Decimal("15.00"),
        days_off=3,
        days_off_start_day=1,
        repair_expense=Decimal("3000.00"),
        repair_day=3,
        delayed_payout_amount=Decimal("500.00"),
        payout_delay_days=5,
    )
    twin = simulate_digital_twin(
        worker_id=uuid.uuid4(),
        request=req,
        earnings=earnings,
        expenses=expenses,
        obligations=obligations,
        as_of_date=today,
    )

    assert len(twin.timeline) == 30
    assert twin.timeline[0].is_day_off is True
    assert twin.timeline[2].extra_scenario_outflow == Decimal("3000.00")
    assert twin.timeline[4].obligation_outflow == Decimal("6000.00")
    assert twin.first_shortfall_date is not None
    assert twin.lowest_expected_balance < Decimal("0.00")
    assert any("negative" in w for w in twin.warnings)


def test_digital_twin_and_proactive_daily_briefing_api(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    twin_resp = client.post(
        "/api/v1/digital-twin/simulate",
        headers=headers,
        json={
            "opening_available_cash": "4500.00",
            "horizon_days": 30,
            "fuel_cost_change_pct": "15.00",
            "days_off": 2,
            "repair_expense": "2500.00",
        },
    )
    assert twin_resp.status_code == 200
    twin = twin_resp.json()
    assert len(twin["timeline"]) == 30
    assert twin["income_forecast"]["method"] == "exponential_smoothing"

    brief_resp = client.get("/api/v1/briefing/daily", headers=headers)
    assert brief_resp.status_code == 200
    brief = brief_resp.json()
    assert brief["is_synthetic_profile"] is True
    assert Decimal(brief["upcoming_14d_obligations"]) == Decimal("5200.00")
    assert len(brief["insights"]) >= 2
    assert any(i["code"] == "income_shock_alert" for i in brief["insights"])
