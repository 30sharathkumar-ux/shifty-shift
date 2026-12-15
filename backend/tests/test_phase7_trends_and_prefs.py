"""Tests for Phase B: Daily trends, weekday/weekend shock context, and alert preferences."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from app.services.income_shock import DailyEarningPoint, evaluate_income_shock


def test_weekly_pattern_note_separates_weekday_and_weekend_averages():
    # Pick a known Sunday so we have deterministic weekdays & weekends
    as_of = date(2026, 12, 13)  # Sunday
    baseline = [
        # Prior weekdays
        DailyEarningPoint(earned_date=as_of - timedelta(days=9), net_of_deductions_amount=Decimal("1000.00"), currency="INR"),
        DailyEarningPoint(earned_date=as_of - timedelta(days=10), net_of_deductions_amount=Decimal("1000.00"), currency="INR"),
        DailyEarningPoint(earned_date=as_of - timedelta(days=11), net_of_deductions_amount=Decimal("1000.00"), currency="INR"),
        DailyEarningPoint(earned_date=as_of - timedelta(days=12), net_of_deductions_amount=Decimal("1000.00"), currency="INR"),
        # Prior weekend
        DailyEarningPoint(earned_date=as_of - timedelta(days=7), net_of_deductions_amount=Decimal("1200.00"), currency="INR"),
    ]
    recent = [
        # Recent weekday
        DailyEarningPoint(earned_date=as_of - timedelta(days=3), net_of_deductions_amount=Decimal("700.00"), currency="INR"),
        DailyEarningPoint(earned_date=as_of - timedelta(days=2), net_of_deductions_amount=Decimal("700.00"), currency="INR"),
        # Recent weekend
        DailyEarningPoint(earned_date=as_of, net_of_deductions_amount=Decimal("600.00"), currency="INR"),
    ]

    res = evaluate_income_shock(
        worker_id=uuid.uuid4(),
        earnings=baseline + recent,
        obligations=[],
        as_of_date=as_of,
    )
    assert res.weekly_pattern_note is not None
    assert "Weekdays:" in res.weekly_pattern_note
    assert "Weekends:" in res.weekly_pattern_note


def test_trends_preferences_and_dismiss_persistence(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    # Trends endpoint returns chronological active-day points
    trends_resp = client.get("/api/v1/summary/trends?days=21", headers=headers)
    assert trends_resp.status_code == 200
    trends = trends_resp.json()
    assert len(trends["points"]) >= 5
    for pt in trends["points"]:
        expected_net = (
            Decimal(pt["gross_recorded_income"])
            - Decimal(pt["platform_deductions"])
            - Decimal(pt["work_expenses"])
        )
        assert Decimal(pt["net_work_earnings"]) == expected_net

    # Analyze & dismiss Ravi's active shock alert
    shock1 = client.post("/api/v1/income-shock/analyze", headers=headers, json={}).json()
    assert shock1["alert_triggered"] is True
    assert shock1["alert_status"] == "active"

    dismiss = client.patch(
        f"/api/v1/income-shock/alerts/{shock1['alert_id']}/dismiss",
        headers=headers,
    )
    assert dismiss.status_code == 200
    assert dismiss.json()["status"] == "dismissed"

    # Re-analyzing same window respects dismissed status
    shock2 = client.post("/api/v1/income-shock/analyze", headers=headers, json={}).json()
    assert shock2["alert_id"] == shock1["alert_id"]
    assert shock2["alert_status"] == "dismissed"

    # Raising worker threshold preference to 60% suppresses alert trigger
    pref_resp = client.patch(
        "/api/v1/workers/me/preferences",
        headers=headers,
        json={"shock_drop_threshold_pct": "60.00", "obligation_horizon_days": 7},
    )
    assert pref_resp.status_code == 200
    assert Decimal(pref_resp.json()["shock_drop_threshold_pct"]) == Decimal("60.00")
    assert pref_resp.json()["obligation_horizon_days"] == 7

    shock3 = client.post("/api/v1/income-shock/analyze", headers=headers, json={}).json()
    assert shock3["alert_triggered"] is False
    assert shock3["status"] == "stable"


def test_export_financial_summary_contains_provenance_and_csv(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    export_resp = client.get("/api/v1/summary/export", headers=headers)
    assert export_resp.status_code == 200
    data = export_resp.json()
    assert data["is_synthetic_profile"] is True
    assert "Net Work Earnings" in data["plain_text_report"]
    assert "QuickBite Delivery" in data["plain_text_report"]
    assert "provenance:" in data["plain_text_report"]
    assert "Section,Label,Amount,Currency,Provenance_or_Note" in data["csv_report"]
    assert "Net Work Earnings" in data["csv_report"]

    # Unauthenticated export rejected
    assert client.get("/api/v1/summary/export").status_code == 401
