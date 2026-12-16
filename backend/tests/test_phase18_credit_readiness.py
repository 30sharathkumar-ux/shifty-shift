"""Phase 18 tests: Credit Readiness, Affordability, Sandbox Partner Workflow & Withdrawal."""

from decimal import Decimal

from app.models.tables import ConsentRecord
from test_ledger_contracts import API, setup_worker
from test_profitability import ledger_entry


def test_credit_readiness_affordability_missing_evidence_and_no_lending(client):
    assert client.get(f"{API}/partner-applications/readiness").status_code == 401

    headers, source, _ = setup_worker(client, "credit-worker")
    ledger_entry(client, headers, "earnings", "2026-12-10", "1200.00", source_id=source["id"])
    ledger_entry(client, headers, "earnings", "2026-12-12", "600.00", source_id=source["id"])

    resp = client.get(f"{API}/partner-applications/readiness", headers=headers)
    assert resp.status_code == 200, resp.text
    r = resp.json()
    assert r["live_lending_enabled"] is False
    assert Decimal(r["net_work_earnings_30d"]) == Decimal("1800.00")
    assert r["active_days_30d"] == 2
    assert Decimal(r["daily_income_min"]) == Decimal("600.00")
    assert Decimal(r["daily_income_max"]) == Decimal("1200.00")
    assert any("No work-related expenses" in m for m in r["missing_evidence"])
    assert any("No active Worker Income Passport" in m for m in r["missing_evidence"])
    assert "protected demographic traits" in r["prohibited_inputs_note"].lower()
    assert "authorized regulated partner" in r["partner_decision_attribution"].lower()


def test_partner_application_consent_errors_and_withdrawal(client, db_session):
    headers, source, _ = setup_worker(client, "credit-app-worker")
    other_headers, _, _ = setup_worker(client, "credit-app-other")
    ledger_entry(client, headers, "earnings", "2026-12-11", "900.00", source_id=source["id"])

    # Missing separate consent -> 422
    no_consent = client.post(
        f"{API}/partner-applications",
        headers=headers,
        json={
            "product_type": "working_capital",
            "requested_amount": "2000.00",
            "separate_consent_confirmed": False,
            "disclosure_acknowledged": True,
        },
    )
    assert no_consent.status_code == 422

    # Missing disclosure acknowledgment -> 422
    no_disc = client.post(
        f"{API}/partner-applications",
        headers=headers,
        json={
            "product_type": "working_capital",
            "requested_amount": "2000.00",
            "separate_consent_confirmed": True,
            "disclosure_acknowledged": False,
        },
    )
    assert no_disc.status_code == 422

    # Export and revoke a passport, then verify revoked passport cannot be attached
    pp = client.post(
        f"{API}/passport",
        headers=headers,
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "purpose": "credit_readiness",
            "expires_in_hours": 24,
            "worker_reviewed": True,
        },
    ).json()
    client.post(f"{API}/passport/{pp['passport_id']}/revoke", headers=headers)
    revoked_attach = client.post(
        f"{API}/partner-applications",
        headers=headers,
        json={
            "product_type": "credit_readiness",
            "requested_amount": "1500.00",
            "passport_id": pp["passport_id"],
            "separate_consent_confirmed": True,
            "disclosure_acknowledged": True,
        },
    )
    assert revoked_attach.status_code == 409

    # Valid sandbox submission
    created = client.post(
        f"{API}/partner-applications",
        headers=headers,
        json={
            "product_type": "two_wheeler_repair",
            "partner_name": "Sandbox NBFC Partner",
            "requested_amount": "2500.00",
            "separate_consent_confirmed": True,
            "disclosure_acknowledged": True,
        },
    )
    assert created.status_code == 201, created.text
    app_data = created.json()
    assert app_data["provider_mode"] == "sandbox_disabled_live"
    assert app_data["status"] == "partner_review_disabled"
    assert "no real loan" in app_data["partner_attribution_note"].lower()

    # Cross-worker withdrawal blocked
    assert (
        client.post(f"{API}/partner-applications/{app_data['id']}/withdraw", headers=other_headers).status_code
        == 404
    )

    # Owner withdraws -> revokes linked consent
    withdrawn = client.post(
        f"{API}/partner-applications/{app_data['id']}/withdraw",
        headers=headers,
    )
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"
    assert withdrawn.json()["withdrawn_at"] is not None

    import uuid
    consent = db_session.get(ConsentRecord, uuid.UUID(app_data["consent_record_id"]))
    assert consent is not None and consent.consent_status == "revoked"
