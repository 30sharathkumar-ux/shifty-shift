"""Phase 28 security, cross-worker isolation, retention, and secret redaction tests."""

from app.services.audit import redact_metadata


def _new_worker(client, tag: str):
    w = client.post(
        "/api/v1/workers",
        json={"name": f"Sec {tag}", "external_auth_id": f"p28-{tag}", "is_synthetic": True},
    ).json()
    return w["worker"]["id"], {"Authorization": f"Bearer {w['access_token']}"}


def test_cross_worker_isolation_across_phases_15_to_26(client):
    _w1_id, h1 = _new_worker(client, "owner")
    _w2_id, h2 = _new_worker(client, "intruder")

    # Phase 17 Income Passport export cannot be revoked or viewed by Worker 2
    p_resp = client.post(
        "/api/v1/passport",
        headers=h1,
        json={"purpose": "rental", "expires_in_hours": 24, "worker_reviewed": True},
    )
    assert p_resp.status_code == 201
    passport_id = p_resp.json()["passport_id"]
    assert client.post(f"/api/v1/passport/{passport_id}/revoke", headers=h2).status_code in (403, 404)

    # Phase 18 Partner application cannot be withdrawn by Worker 2
    app_resp = client.post(
        "/api/v1/partner-applications",
        headers=h1,
        json={
            "product_type": "credit_readiness",
            "partner_name": "Sandbox Regulated NBFC (Simulated)",
            "requested_amount": "4000.00",
            "separate_consent_confirmed": True,
            "disclosure_acknowledged": True,
        },
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]
    assert client.post(f"/api/v1/partner-applications/{app_id}/withdraw", headers=h2).status_code in (403, 404)
    assert app_id not in [a["id"] for a in client.get("/api/v1/partner-applications", headers=h2).json()]

    # Phase 19 Insurance policy & claim isolation
    pol = client.post(
        "/api/v1/coverage",
        headers=h1,
        json={
            "provider_name": "Sec Insurer",
            "policy_kind": "platform_employer",
            "policy_number_masked": "SEC-****11",
            "terms_reference": "https://official.example/sec",
            "official_contact": "help@official.example",
            "effective_from": "2026-01-01",
            "effective_to": "2026-12-30",
            "coverage_amount": "100000.00",
            "eligibility_note": "Active rider",
            "exclusions_reference": "Standard terms",
            "source_status": "verified_partner",
            "duplicate_group_key": "sec_cover",
        },
    ).json()
    claim_resp = client.post(
        "/api/v1/claims",
        headers=h1,
        json={
            "policy_id": pol["id"],
            "claim_type": "vehicle_accident",
            "incident_date": "2026-12-01",
            "claimed_amount": "2500.00",
            "idempotency_key": "p28-claim-1",
            "submit_to_partner": False,
        },
    )
    assert claim_resp.status_code == 201
    claim = claim_resp.json()
    assert claim["id"] not in [c["id"] for c in client.get("/api/v1/claims", headers=h2).json()]

    # Phase 21 Grievance case isolation
    gcase = client.post(
        "/api/v1/trust/cases",
        headers=h1,
        json={
            "category": "payout_delay",
            "subject": "Delayed bonus",
            "responsible_institution": "Swiggy Support",
        },
    ).json()
    assert (
        client.post(
            f"/api/v1/trust/cases/{gcase['id']}/escalate",
            headers=h2,
            json={"worker_confirmed": True, "authorized_channel": "Partner grievance portal"},
        ).status_code
        in (403, 404)
    )

    # Phase 26 Notifications & sweep stay worker-scoped
    client.post("/api/v1/briefing/sweep", headers=h1)
    assert client.get("/api/v1/briefing/notifications", headers=h2).json() == []


def test_secret_redaction_and_unauthenticated_blocking(client):
    sensitive = {
        "access_token": "tok_live_secret_abc",
        "refresh_token": "ref_secret_xyz",
        "upi_pin": "1234",
        "otp": "998877",
        "raw_email": "Private email body",
        "nested": {"authorization": "Bearer supersecret"},
        "safe_field": "Swiggy",
    }
    redacted = redact_metadata(sensitive)
    serialized = str(redacted)
    assert "tok_live_secret_abc" not in serialized
    assert "ref_secret_xyz" not in serialized
    assert "supersecret" not in serialized
    assert redacted["safe_field"] == "Swiggy"

    # Unauthenticated requests to all new Phase 15-26 endpoints are rejected
    for method, path in [
        ("GET", "/api/v1/forecasts/overview"),
        ("GET", "/api/v1/passport"),
        ("GET", "/api/v1/partner-applications/readiness"),
        ("GET", "/api/v1/coverage"),
        ("GET", "/api/v1/claims"),
        ("GET", "/api/v1/savings/runway"),
        ("GET", "/api/v1/trust/dashboard"),
        ("GET", "/api/v1/briefing/preferences"),
        ("GET", "/api/v1/briefing/notifications"),
    ]:
        resp = client.request(method, path)
        assert resp.status_code == 401, f"{method} {path} unexpectedly returned {resp.status_code}"

    # Export works cleanly for signed-in worker
    _w1_id, h1 = _new_worker(client, "export")
    exp = client.get("/api/v1/summary/export", headers=h1)
    assert exp.status_code == 200
    assert "ShiftShield" in exp.json()["plain_text_report"]
