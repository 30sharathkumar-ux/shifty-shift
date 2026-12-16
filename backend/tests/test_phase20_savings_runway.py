"""Phase 20 tests: Adaptive Savings, Financial Runway & Zero Automatic Transfers."""

from datetime import date, timedelta
from decimal import Decimal

from test_ledger_contracts import API, setup_worker


def test_savings_runway_known_answer_zero_denominator_and_unpaid_obligations(client):
    assert client.get(f"{API}/savings/runway").status_code == 401

    headers, _, _ = setup_worker(client, "savings-worker")

    # With no expenses or obligations -> unknown denominator handled safely (no division by zero)
    unknown = client.get(f"{API}/savings/runway", headers=headers).json()
    assert unknown["runway_status"] == "unknown_denominator"
    assert unknown["estimated_runway_days"] is None
    assert unknown["transfers_executed"] is False
    assert unknown["automatic_debits_enabled"] is False
    assert any("No recorded household essentials" in f for f in unknown["missing_data_flags"])

    # Create a reserve of ₹4,500 and test daily essentials ₹450 -> exact 10.00 estimated days
    res = client.post(
        f"{API}/reserves",
        headers=headers,
        json={"goal_name": "Emergency Buffer", "target_amount": "6000.00", "current_amount": "4500.00"},
    )
    assert res.status_code == 201

    ob = client.post(
        f"{API}/obligations",
        headers=headers,
        json={
            "title": "Room Rent",
            "category": "rent",
            "amount": "3500.00",
            "due_date": (date.today() + timedelta(days=5)).isoformat(),
            "is_essential": True,
        },
    )
    assert ob.status_code == 201

    runway = client.get(
        f"{API}/savings/runway",
        headers=headers,
        params={"daily_essentials_override": "450.00", "target_runway_days": 14},
    )
    assert runway.status_code == 200, runway.text
    data = runway.json()
    assert data["runway_status"] == "estimated"
    assert Decimal(data["available_reserve_total"]) == Decimal("4500.00")
    assert Decimal(data["daily_essential_outflow"]) == Decimal("450.00")
    assert Decimal(data["estimated_runway_days"]) == Decimal("10.00")
    assert Decimal(data["unpaid_obligations_total"]) == Decimal("3500.00")
    assert len(data["unpaid_obligations"]) == 1
    assert data["transfers_executed"] is False
    assert data["automatic_debits_enabled"] is False

    # Scenario comparison via POST /savings/runway/plan
    plan = client.post(
        f"{API}/savings/runway/plan",
        headers=headers,
        json={
            "reserve_override": "9000.00",
            "daily_essentials_override": "450.00",
            "target_runway_days": 20,
            "hypothetical_income_drop_pct": "30.00",
        },
    )
    assert plan.status_code == 200
    assert Decimal(plan.json()["estimated_runway_days"]) == Decimal("20.00")
    assert plan.json()["transfers_executed"] is False

    # Zero override handled cleanly without division by zero
    zero_div = client.get(
        f"{API}/savings/runway",
        headers=headers,
        params={"daily_essentials_override": "0.00"},
    )
    assert zero_div.status_code == 200
    assert zero_div.json()["runway_status"] == "unknown_denominator"
    assert zero_div.json()["estimated_runway_days"] is None
