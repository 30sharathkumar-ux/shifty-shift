"""End-to-end verification of the 4-5 minute hackathon demo script (Section 17 & 18)."""

from decimal import Decimal


def test_full_section_17_demo_walkthrough_end_to_end(client):
    # 1. Seed the 3 synthetic profiles
    seed_resp = client.post("/api/v1/demo/profiles/seed")
    assert seed_resp.status_code == 200
    profiles = seed_resp.json()
    assert len(profiles) == 3

    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    # 2. 0:35-1:10 — Unified income dashboard: verify independent arithmetic on Ravi's ledger
    earnings = client.get("/api/v1/earnings", headers=headers).json()
    expenses = client.get("/api/v1/expenses", headers=headers).json()
    summary = client.get("/api/v1/summary/net-earnings", headers=headers).json()

    expected_gross_income = sum(
        (
            Decimal(e["gross_amount"]) + Decimal(e["incentive_amount"]) + Decimal(e["tip_amount"])
            for e in earnings
        ),
        Decimal("0.00"),
    )
    expected_deductions = sum((Decimal(e["deduction_amount"]) for e in earnings), Decimal("0.00"))
    expected_work_expenses = sum(
        (Decimal(x["amount"]) for x in expenses if x["expense_type"] == "work_related"),
        Decimal("0.00"),
    )
    expected_household_expenses = sum(
        (Decimal(x["amount"]) for x in expenses if x["expense_type"] == "household"),
        Decimal("0.00"),
    )
    expected_net = expected_gross_income - expected_deductions - expected_work_expenses

    assert Decimal(summary["gross_recorded_income"]) == expected_gross_income
    assert Decimal(summary["platform_deductions"]) == expected_deductions
    assert Decimal(summary["recorded_work_expenses"]) == expected_work_expenses
    assert Decimal(summary["recorded_household_expenses"]) == expected_household_expenses
    assert Decimal(summary["net_work_earnings"]) == expected_net
    assert len(summary["source_breakdown"]) == 2  # QuickBite Delivery + CityRide Cabs

    # 3. 1:10-1:55 — Income Shock Radar
    shock = client.post("/api/v1/income-shock/analyze", headers=headers, json={}).json()
    assert shock["status"] == "alert_triggered"
    assert shock["alert_triggered"] is True
    assert Decimal(shock["percentage_change"]) < Decimal("-25.00")
    assert Decimal(shock["upcoming_essential_total"]) == Decimal("5200.00")

    # 4. 1:55-2:45 — What-if simulator (₹4,500 cash, ₹3,000 expected -> 35% drop: ₹1,300 -> ₹250)
    sim = client.post(
        "/api/v1/scenarios/simulate",
        headers=headers,
        json={
            "scenario_type": "demo_income_drop_35",
            "available_cash": "4500.00",
            "baseline_expected_income": "3000.00",
            "period_days": 7,
            "income_drop_pct": "35.00",
            "persist_run": True,
        },
    ).json()
    assert Decimal(sim["baseline_projected_discretionary"]) == Decimal("1300.00")
    assert Decimal(sim["scenario_income"]) == Decimal("1950.00")
    assert Decimal(sim["scenario_projected_discretionary"]) == Decimal("250.00")

    # 5. 2:45-3:25 — Voice financial copilot in Kannada
    voice = client.post(
        "/api/v1/voice/utterance",
        headers=headers,
        json={
            "transcript_text": "Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?",
            "available_cash": "4500.00",
            "expected_income": "3000.00",
        },
    ).json()
    assert voice["detected_language"] == "kn"
    assert voice["copilot_response"]["intent"] == "safe_to_spend"
    assert "run_income_shock_analysis" in [
        t["tool_name"] for t in voice["copilot_response"]["tool_traces"]
    ]

    # 6. 3:25-4:00 — ScamShield
    scam = client.post(
        "/api/v1/scamshield/analyze",
        headers=headers,
        json={
            "message_text": "Pay ₹10 immediately to unblock your Paytm payout account via https://bit.ly/unblock"
        },
    ).json()
    assert scam["assessment_status"] == "high_risk_indicators"
    assert scam["is_guaranteed_safe"] is False
    assert len(scam["indicators"]) >= 3

    # 7. 4:00-4:30 — Paytm sandbox integration concept
    incentives = client.get("/api/v1/integrations/paytm/sample-incentives", headers=headers).json()
    payout = client.post(
        "/api/v1/integrations/paytm/payouts",
        headers=headers,
        json={
            "incentive_id": incentives[0]["incentive_id"],
            "amount": incentives[0]["amount"],
            "user_confirmed": True,
        },
    ).json()
    assert payout["is_sandbox"] is True
    assert payout["provider_mode"] == "mock_sandbox"
    assert payout["state"] == "success"
