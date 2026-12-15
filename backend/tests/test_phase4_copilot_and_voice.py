"""Tests for Phase 4: LangGraph copilot, tool grounding, confirmation flow, and voice status."""

from decimal import Decimal


def _ravi_headers(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    return {"Authorization": f"Bearer {ravi['access_token']}"}, ravi["worker"]["id"]


def test_copilot_record_entry_requires_confirmation_and_persists_on_confirm(client):
    worker_resp = client.post(
        "/api/v1/workers",
        json={
            "name": "Kiran",
            "external_auth_id": "copilot-kiran",
            "preferred_language": "en",
            "categories": [{"category": "delivery"}],
        },
    ).json()
    headers = {"Authorization": f"Bearer {worker_resp['access_token']}"}
    client.post(
        "/api/v1/sources",
        headers=headers,
        json={"source_name": "QuickBite Delivery", "work_category": "delivery"},
    )

    # Section 10.5 example interaction
    q = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={
            "message": "I earned ₹900 from delivery today, spent ₹180 on petrol, and ₹70 on food. How much did I make?"
        },
    )
    assert q.status_code == 200
    data = q.json()
    assert data["intent"] == "record_entry"
    assert data["requires_confirmation"] is True
    assert len(data["proposed_earnings"]) == 1
    assert Decimal(data["proposed_earnings"][0]["gross_amount"]) == Decimal("900.00")
    assert len(data["proposed_expenses"]) == 2
    assert {e["expense_type"] for e in data["proposed_expenses"]} == {"work_related", "household"}

    # Nothing saved in ledger before explicit confirmation
    assert len(client.get("/api/v1/earnings", headers=headers).json()) == 0
    assert len(client.get("/api/v1/expenses", headers=headers).json()) == 0

    # Unconfirmed submit rejected
    bad_confirm = client.post(
        "/api/v1/copilot/confirm-entries",
        headers=headers,
        json={
            "confirmed": False,
            "earnings": data["proposed_earnings"],
            "expenses": data["proposed_expenses"],
        },
    )
    assert bad_confirm.status_code == 422

    # Confirmed submit saves records and recalculates net work earnings = 900 - 180 = 720
    confirm = client.post(
        "/api/v1/copilot/confirm-entries",
        headers=headers,
        json={
            "confirmed": True,
            "earnings": data["proposed_earnings"],
            "expenses": data["proposed_expenses"],
        },
    )
    assert confirm.status_code == 201
    res = confirm.json()
    assert len(res["saved_earning_ids"]) == 1
    assert len(res["saved_expense_ids"]) == 2
    assert Decimal(res["summary_after_save"]["net_work_earnings"]) == Decimal("720.00")
    assert Decimal(res["summary_after_save"]["recorded_household_expenses"]) == Decimal("70.00")


def test_copilot_kannada_voice_utterance_and_deterministic_tools(client):
    headers, _ravi_id = _ravi_headers(client)

    voice_status = client.get("/api/v1/voice/status")
    assert voice_status.status_code == 200
    assert "not_configured" in voice_status.json()["stt_provider_mode"]

    # Section 17 Kannada demo utterance
    utterance = client.post(
        "/api/v1/voice/utterance",
        headers=headers,
        json={
            "transcript_text": "Nanna income kadime aagide. Ee tingalu rent pay madoke agutta?",
            "available_cash": "4500.00",
            "expected_income": "3000.00",
        },
    )
    assert utterance.status_code == 200
    vdata = utterance.json()
    assert vdata["detected_language"] == "kn"
    copilot_res = vdata["copilot_response"]
    assert copilot_res["intent"] == "safe_to_spend"
    tool_names = [t["tool_name"] for t in copilot_res["tool_traces"]]
    assert "run_income_shock_analysis" in tool_names
    assert "calculate_safe_to_spend" in tool_names
    assert "5200.00 INR" in copilot_res["supporting_figures"]["known_essential_obligations_14d"]

    # What-if scenario query matches Section 17 math (1950 income, 250 discretionary)
    what_if = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={
            "message": "What if I earn 35% less next week?",
            "available_cash": "4500.00",
            "expected_income": "3000.00",
        },
    )
    assert what_if.status_code == 200
    wdata = what_if.json()
    assert wdata["intent"] == "what_if_scenario"
    assert wdata["supporting_figures"]["scenario_income"] == "1950.00 INR"
    assert wdata["supporting_figures"]["scenario_projected_discretionary"] == "250.00 INR"

    # Fuel expense query uses Ravi's actual ledger (220 + 260 = 480.00 INR)
    fuel = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "How much did fuel cost me this month?"},
    )
    assert fuel.status_code == 200
    assert fuel.json()["supporting_figures"]["fuel_expenses_total"] == "480.00 INR"


def test_copilot_safety_guardrail_and_source_isolation(client):
    w1 = client.post(
        "/api/v1/workers",
        json={"name": "W1", "external_auth_id": "cop-w1"},
    ).json()
    w2 = client.post(
        "/api/v1/workers",
        json={"name": "W2", "external_auth_id": "cop-w2"},
    ).json()
    h1 = {"Authorization": f"Bearer {w1['access_token']}"}
    h2 = {"Authorization": f"Bearer {w2['access_token']}"}

    src1 = client.post(
        "/api/v1/sources",
        headers=h1,
        json={"source_name": "W1 Source", "work_category": "delivery"},
    ).json()

    # Safety warning when credential/transfer terms appear
    warn_resp = client.post(
        "/api/v1/copilot/query",
        headers=h1,
        json={"message": "Transfer money and here is my UPI PIN"},
    )
    assert warn_resp.status_code == 200
    assert any("never requests UPI PINs" in w for w in warn_resp.json()["warnings"])

    # Worker 2 cannot confirm an entry against Worker 1's source_id
    cross_confirm = client.post(
        "/api/v1/copilot/confirm-entries",
        headers=h2,
        json={
            "confirmed": True,
            "earnings": [
                {
                    "source_id": src1["id"],
                    "source_name": "W1 Source",
                    "gross_amount": "500.00",
                    "earned_at": "2026-12-12T10:00:00Z",
                }
            ],
            "expenses": [],
        },
    )
    assert cross_confirm.status_code == 422
