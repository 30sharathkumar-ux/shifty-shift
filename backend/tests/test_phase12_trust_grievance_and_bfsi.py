"""Tests for Phase 12: Trust/Grievance Center & 4-Pillar Gig Worker BFSI Bundle."""

def _ravi_headers(client):
    profiles = client.post("/api/v1/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    meera = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-meera")
    return (
        {"Authorization": f"Bearer {ravi['access_token']}"},
        {"Authorization": f"Bearer {meera['access_token']}"},
    )


def test_bfsi_bundle_and_grievance_lifecycle_with_isolation(client):
    ravi_hdr, meera_hdr = _ravi_headers(client)

    bundle = client.get("/api/v1/trust/bfsi-bundle", headers=ravi_hdr)
    assert bundle.status_code == 200
    b_data = bundle.json()
    keys = [p["key"] for p in b_data["pillars"]]
    assert keys == ["payments", "credit_readiness", "insurance_protection", "savings"]
    assert "not regulated loan underwriting" in b_data["disclaimer"].lower()
    assert b_data["open_grievances_count"] == 0

    # File payout delay grievance + scam report grievance
    g1 = client.post(
        "/api/v1/trust/grievances",
        headers=ravi_hdr,
        json={
            "category": "payout_delay",
            "subject": "Delayed QuickBite Payout",
            "description": "Shift payout of 900 pending beyond 24h",
            "disputed_amount": "900.00",
        },
    )
    assert g1.status_code == 201
    t1 = g1.json()
    assert t1["ticket_id"].startswith("GRV-")
    assert t1["status"] == "open_under_review"

    g2 = client.post(
        "/api/v1/trust/grievances",
        headers=ravi_hdr,
        json={
            "category": "scam_report",
            "subject": "Fake KYC OTP Call",
            "description": "Caller asked for UPI PIN",
        },
    )
    assert g2.status_code == 201
    assert g2.json()["status"] == "escalated_npci_1930"

    # Cross-worker isolation: Meera cannot see or resolve Ravi's ticket
    assert len(client.get("/api/v1/trust/grievances", headers=meera_hdr).json()) == 0
    assert (
        client.post(f"/api/v1/trust/grievances/{t1['ticket_id']}/resolve", headers=meera_hdr).status_code
        == 404
    )

    bundle_after_file = client.get("/api/v1/trust/bfsi-bundle", headers=ravi_hdr).json()
    assert bundle_after_file["open_grievances_count"] == 2

    # Resolve ticket 1
    res = client.post(f"/api/v1/trust/grievances/{t1['ticket_id']}/resolve", headers=ravi_hdr)
    assert res.status_code == 200
    assert res.json()["status"] == "resolved"

    bundle_after_resolve = client.get("/api/v1/trust/bfsi-bundle", headers=ravi_hdr).json()
    assert bundle_after_resolve["open_grievances_count"] == 1


def test_voice_copilot_bfsi_bundle_and_grievance_staging(client):
    ravi_hdr, _ = _ravi_headers(client)

    b_voice = client.post(
        "/api/v1/copilot/query",
        headers=ravi_hdr,
        json={"message": "Show my BFSI bundle"},
    )
    assert b_voice.status_code == 200
    bd = b_voice.json()
    assert bd["intent"] == "bfsi_bundle"
    assert "payments" in bd["supporting_figures"]
    assert "credit_readiness" in bd["supporting_figures"]
    assert "insurance_protection" in bd["supporting_figures"]
    assert "savings" in bd["supporting_figures"]

    g_voice = client.post(
        "/api/v1/copilot/query",
        headers=ravi_hdr,
        json={"message": "File grievance delayed payout 900"},
    )
    assert g_voice.status_code == 200
    gd = g_voice.json()
    assert gd["intent"] == "grievance_action"
    assert gd["requires_confirmation"] is True
    assert gd["ui_action"]["type"] == "propose_grievance"
    assert gd["ui_action"]["disputed_amount"] == "900.00"
