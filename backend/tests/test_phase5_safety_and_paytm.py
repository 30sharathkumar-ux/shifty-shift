"""Tests for Phase 5: ScamShield, consent revocation, audit logs, and Paytm sandbox adapter."""

from app.services.scamshield import analyze_suspicious_message


def test_scamshield_flags_indicators_and_never_guarantees_benign_safe():
    scam_text = (
        "URGENT: Your Paytm account is blocked! Pay ₹10 to unblock immediately "
        "or share your OTP at https://bit.ly/verify-now and install AnyDesk."
    )
    res = analyze_suspicious_message(scam_text)
    assert res.assessment_status == "high_risk_indicators"
    assert res.is_guaranteed_safe is False
    codes = {ind.code for ind in res.indicators}
    assert {
        "upi_pin_otp_request",
        "unlock_fee_or_collect_request",
        "remote_access_request",
        "artificial_urgency",
        "suspicious_link",
    }.issubset(codes)

    benign_text = "Your weekly shift summary for Tuesday is ready in your dashboard."
    benign = analyze_suspicious_message(benign_text)
    assert benign.assessment_status == "no_known_indicators_found"
    assert benign.is_guaranteed_safe is False
    assert "cannot guarantee" in benign.disclaimer.lower()


def test_scamshield_consent_revocation_and_access_control(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    by_id = {p["worker"]["external_auth_id"]: p for p in profiles}
    ravi_h = {"Authorization": f"Bearer {by_id['demo-ravi']['access_token']}"}
    meera_h = {"Authorization": f"Bearer {by_id['demo-meera']['access_token']}"}

    # ScamShield endpoint logs an audit event
    scam_resp = client.post(
        "/api/v1/scamshield/analyze",
        headers=ravi_h,
        json={"message_text": "Pay ₹10 to unblock your wallet immediately"},
    )
    assert scam_resp.status_code == 200
    assert scam_resp.json()["assessment_status"] == "high_risk_indicators"

    # Ravi sees his consent records and revokes one
    consents = client.get("/api/v1/consent", headers=ravi_h).json()
    assert len(consents) >= 2
    consent_id = consents[0]["id"]

    # Meera cannot revoke Ravi's consent
    assert client.post(f"/api/v1/consent/{consent_id}/revoke", headers=meera_h).status_code == 403

    revoked = client.post(f"/api/v1/consent/{consent_id}/revoke", headers=ravi_h)
    assert revoked.status_code == 200
    assert revoked.json()["consent_status"] == "revoked"
    assert revoked.json()["revoked_at"] is not None

    # Ravi's audit log includes scamshield_analyzed and consent_revoked
    ravi_audit = client.get("/api/v1/audit/events", headers=ravi_h).json()
    event_types = {e["event_type"] for e in ravi_audit}
    assert "scamshield_analyzed" in event_types
    assert "consent_revoked" in event_types


def test_paytm_sandbox_payout_adapter_states_and_isolation(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    by_id = {p["worker"]["external_auth_id"]: p for p in profiles}
    ravi_h = {"Authorization": f"Bearer {by_id['demo-ravi']['access_token']}"}
    meera_h = {"Authorization": f"Bearer {by_id['demo-meera']['access_token']}"}

    samples = client.get("/api/v1/integrations/paytm/sample-incentives", headers=ravi_h)
    assert samples.status_code == 200
    assert len(samples.json()) >= 1
    assert all(s["is_sandbox"] is True for s in samples.json())

    # Requires user confirmation
    unconfirmed = client.post(
        "/api/v1/integrations/paytm/payouts",
        headers=ravi_h,
        json={"incentive_id": "SIM-INC-RAIN-01", "amount": "450.00", "user_confirmed": False},
    )
    assert unconfirmed.status_code == 422

    # Success sandbox flow
    ok_payout = client.post(
        "/api/v1/integrations/paytm/payouts",
        headers=ravi_h,
        json={"incentive_id": "SIM-INC-RAIN-01", "amount": "450.00", "user_confirmed": True},
    )
    assert ok_payout.status_code == 201
    pdata = ok_payout.json()
    assert pdata["is_sandbox"] is True
    assert pdata["provider_mode"] == "mock_sandbox"
    assert pdata["state"] == "success"
    assert pdata["state_history"] == ["draft", "awaiting_approval", "initiated", "success"]

    # Another worker cannot query Ravi's payout reference
    assert (
        client.get(
            f"/api/v1/integrations/paytm/payouts/{pdata['provider_reference']}",
            headers=meera_h,
        ).status_code
        == 404
    )

    # Simulated failure flow
    fail_payout = client.post(
        "/api/v1/integrations/paytm/payouts",
        headers=ravi_h,
        json={
            "incentive_id": "SIM-INC-FUEL-02",
            "amount": "300.00",
            "user_confirmed": True,
            "simulate_failure": True,
        },
    )
    assert fail_payout.status_code == 201
    assert fail_payout.json()["state"] == "failed"
