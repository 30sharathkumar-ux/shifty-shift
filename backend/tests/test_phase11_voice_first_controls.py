"""Tests for Phase 11: 100% voice-first navigation, briefing, digital twin, scam check, and multilingual logging."""

from decimal import Decimal


def _ravi_headers(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    return {"Authorization": f"Bearer {ravi['access_token']}"}


def test_voice_actions_navigation_confirm_and_proposals(client):
    headers = _ravi_headers(client)

    nav = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Open digital twin"},
    )
    assert nav.status_code == 200
    assert nav.json()["intent"] == "voice_action"
    assert nav.json()["ui_action"] == {"type": "navigate", "tab": "Plan", "sub_tab": "twin"}

    lang = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Speak in Kannada"},
    )
    assert lang.status_code == 200
    assert lang.json()["ui_action"] == {"type": "switch_language", "language": "kn"}

    prof = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Switch profile to Meera"},
    )
    assert prof.status_code == 200
    assert prof.json()["ui_action"] == {"type": "switch_profile", "profile_query": "meera"}

    bill = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Add rent bill 6000 due in 5 days"},
    )
    assert bill.status_code == 200
    assert bill.json()["requires_confirmation"] is True
    assert bill.json()["ui_action"]["type"] == "propose_obligation"
    assert bill.json()["ui_action"]["amount"] == "6000.00"
    assert bill.json()["ui_action"]["due_days"] == 5

    confirm = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Yes confirm"},
    )
    assert confirm.status_code == 200
    assert confirm.json()["ui_action"] == {"type": "confirm_pending"}


def test_voice_daily_briefing_digital_twin_scam_check_and_hinglish_logging(client):
    headers = _ravi_headers(client)

    brief = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Give me my daily briefing"},
    )
    assert brief.status_code == 200
    assert brief.json()["intent"] == "daily_briefing"
    assert "briefing_headline" in brief.json()["supporting_figures"]

    twin = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "What happens if petrol cost increases 15% and I don't work for 3 days?"},
    )
    assert twin.status_code == 200
    assert twin.json()["intent"] == "digital_twin"
    assert "twin_ending_expected_balance" in twin.json()["supporting_figures"]

    scam = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={
            "message": "Check scam: URGENT your payout wallet is suspended pay 10 to unblock at https://bit.ly/x"
        },
    )
    assert scam.status_code == 200
    assert scam.json()["intent"] == "scam_check"
    assert int(scam.json()["supporting_figures"]["indicators_found"]) >= 2

    hinglish = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Aaj maine 1500 kamaya aur 350 petrol pe kharch kiya"},
    )
    assert hinglish.status_code == 200
    h_data = hinglish.json()
    assert h_data["intent"] == "record_entry"
    assert h_data["requires_confirmation"] is True
    assert Decimal(h_data["proposed_earnings"][0]["gross_amount"]) == Decimal("1500.00")
    assert Decimal(h_data["proposed_expenses"][0]["amount"]) == Decimal("350.00")
    assert h_data["proposed_expenses"][0]["category"] == "Fuel"
