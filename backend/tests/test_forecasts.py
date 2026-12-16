"""Phase 15 tests: Income & Expense Forecasting, Walk-Forward Backtest & Isolation."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from app.schemas.forecasts import ForecastResponse
from app.services.financial_engine import DetailedObligationInput
from app.services.forecasting import (
    ForecastEarningPoint,
    ForecastExpensePoint,
    PendingSettlementPoint,
    generate_forecast,
)
from test_ledger_contracts import API, setup_worker


def test_reproducible_weekday_backtest_and_no_lookahead():
    as_of = date(2026, 12, 14)
    # 21-day clean weekday pattern: Mon-Fri ~600, Sat-Sun ~1200
    earnings = []
    expenses = []
    for offset in range(21, 0, -1):
        d = as_of - timedelta(days=offset)
        amt = Decimal("1200.00") if d.weekday() in (5, 6) else Decimal("600.00")
        earnings.append(ForecastEarningPoint(earned_date=d, net_of_deductions=amt, currency="INR"))
        expenses.append(ForecastExpensePoint(spent_date=d, amount=Decimal("120.00"), expense_type="work_related", currency="INR"))
        expenses.append(ForecastExpensePoint(spent_date=d, amount=Decimal("250.00"), expense_type="personal", currency="INR"))

    # Add a future earning after as_of that MUST NOT leak into the forecast
    earnings_with_future = earnings + [
        ForecastEarningPoint(earned_date=as_of + timedelta(days=2), net_of_deductions=Decimal("9999.00"), currency="INR")
    ]

    r1 = generate_forecast(
        worker_id=uuid.uuid4(),
        is_synthetic=True,
        horizon_days=14,
        currency="INR",
        earnings=earnings,
        expenses=expenses,
        pending_settlements=[PendingSettlementPoint(due_date=as_of + timedelta(days=3), remaining_expected=Decimal("450.00"), currency="INR")],
        obligations=[DetailedObligationInput(title="Rent", category="rent", amount=Decimal("4000.00"), currency="INR", due_date=as_of + timedelta(days=5), is_essential=True, status="upcoming")],
        as_of_date=as_of,
    )
    r2 = generate_forecast(
        worker_id=r1.worker_id,
        is_synthetic=True,
        horizon_days=14,
        currency="INR",
        earnings=earnings_with_future,
        expenses=expenses,
        pending_settlements=[PendingSettlementPoint(due_date=as_of + timedelta(days=3), remaining_expected=Decimal("450.00"), currency="INR")],
        obligations=[DetailedObligationInput(title="Rent", category="rent", amount=Decimal("4000.00"), currency="INR", due_date=as_of + timedelta(days=5), is_essential=True, status="upcoming")],
        as_of_date=as_of,
    )

    assert r1.status == "ready"
    assert r1.model_name in {"weekday_median", "seasonal_weekday_blend"}
    assert r1.baseline_comparisons == r2.baseline_comparisons
    assert r1.income_band == r2.income_band
    assert len(r1.baseline_comparisons) == 4
    assert sum(1 for m in r1.baseline_comparisons if m.selected) == 1
    assert r1.work_expense_band.daily_expected == Decimal("120.00")
    assert r1.pending_settlements_total == Decimal("450.00")
    assert r1.scheduled_obligations_total == Decimal("4000.00")
    assert "not guaranteed" in r1.disclaimer.lower()
    assert len(r1.daily_breakdown) == 14


def test_no_fabricated_improvement_on_constant_series():
    as_of = date(2026, 12, 14)
    earnings = [
        ForecastEarningPoint(earned_date=as_of - timedelta(days=d), net_of_deductions=Decimal("800.00"), currency="INR")
        for d in range(10, 0, -1)
    ]
    res = generate_forecast(
        worker_id=uuid.uuid4(),
        is_synthetic=True,
        horizon_days=7,
        currency="INR",
        earnings=earnings,
        expenses=[],
        pending_settlements=[],
        obligations=[],
        as_of_date=as_of,
    )
    assert res.status == "ready"
    # Simpler baseline wins tie-breaker when all MAEs are 0.00
    assert res.model_name == "naive_median"


def test_sparse_history_fallback_and_irregular_schedule():
    as_of = date(2026, 12, 14)
    earnings = [
        ForecastEarningPoint(earned_date=as_of - timedelta(days=6), net_of_deductions=Decimal("700.00"), currency="INR"),
        ForecastEarningPoint(earned_date=as_of - timedelta(days=1), net_of_deductions=Decimal("900.00"), currency="INR"),
    ]
    res = generate_forecast(
        worker_id=uuid.uuid4(),
        is_synthetic=True,
        horizon_days=7,
        currency="INR",
        earnings=earnings,
        expenses=[],
        pending_settlements=[],
        obligations=[],
        as_of_date=as_of,
    )
    assert res.status == "sparse_fallback"
    assert res.model_name == "sparse_fallback"
    assert res.irregular_schedule is True
    assert res.model_disabled_reason is not None
    assert res.income_band.daily_low < res.income_band.daily_expected < res.income_band.daily_high


def test_model_disabled_when_backtest_quality_inadequate():
    as_of = date(2026, 12, 14)
    # Only 4 calendar days -> warmup 3 -> only 1 eval point (< 3 minimum)
    earnings = [
        ForecastEarningPoint(earned_date=as_of - timedelta(days=d), net_of_deductions=Decimal("500.00"), currency="INR")
        for d in range(3, -1, -1)
    ]
    res = generate_forecast(
        worker_id=uuid.uuid4(),
        is_synthetic=True,
        horizon_days=7,
        currency="INR",
        earnings=earnings,
        expenses=[],
        pending_settlements=[],
        obligations=[],
        as_of_date=as_of,
    )
    assert res.status == "disabled_inadequate_quality"
    assert res.model_name == "disabled_inadequate_quality"
    assert res.model_disabled_reason is not None


def test_forecast_api_persistence_and_worker_isolation(client):
    assert client.get(f"{API}/forecasts").status_code == 401

    profiles = client.post(f"{API}/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    ravi_headers = {"Authorization": f"Bearer {ravi['access_token']}"}
    other_headers, _, _ = setup_worker(client, "forecast-other")

    overview_before = client.get(f"{API}/forecasts", headers=ravi_headers, params={"horizon_days": 14})
    assert overview_before.status_code == 200, overview_before.text
    assert overview_before.json()["preview"]["horizon_days"] == 14

    created = client.post(
        f"{API}/forecasts",
        headers=ravi_headers,
        json={"horizon_days": 14, "currency": "INR"},
    )
    assert created.status_code == 201, created.text
    run = ForecastResponse.model_validate(created.json())
    assert run.run_id is not None
    assert run.model_version == "forecast-v1"
    assert len(run.data_snapshot_hash) == 64

    overview_after = client.get(f"{API}/forecasts", headers=ravi_headers).json()
    assert len(overview_after["recent_runs"]) == 1
    assert overview_after["recent_runs"][0]["id"] == str(run.run_id)

    fetched = client.get(f"{API}/forecasts/{run.run_id}", headers=ravi_headers)
    assert fetched.status_code == 200
    assert fetched.json()["run_id"] == str(run.run_id)

    # Strict cross-worker isolation
    assert client.get(f"{API}/forecasts/{run.run_id}", headers=other_headers).status_code == 404
