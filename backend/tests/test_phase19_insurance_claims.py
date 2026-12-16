"""Phase 19 tests: Insurance Coverage Inventory, Duplicate Detection, Consent & Idempotent Claims."""

from datetime import date, datetime, timezone
import uuid

from app.models.ledger import FinancialEvidence
from test_ledger_contracts import API, setup_worker


def test_coverage_inventory_expiry_duplicates_and_no_auto_enroll(client):
    assert client.get(f"{API}/coverage").status_code == 401

    headers, _, _ = setup_worker(client, "ins-worker")

    # Add two overlapping active accident policies + one expired policy
    p1 = client.post(
        f"{API}/coverage",
        headers=headers,
        json={
            "provider_name": "QuickBite Group Accident",
            "policy_kind": "platform_employer",
            "policy_number_masked": "QB-ACC-8821",
            "terms_reference": "QB-TERMS-2026",
            "official_contact": "claims@quickbite-demo.invalid",
            "effective_from": "2026-01-01",
            "effective_to": "2027-01-31",
            "coverage_amount": "100000.00",
            "eligibility_note": "Active shift riders",
            "exclusions_reference": "Excludes non-duty travel",
            "source_status": "verified_partner",
            "duplicate_group_key": "accident_cover",
        },
    )
    assert p1.status_code == 201, p1.text

    p2 = client.post(
        f"{API}/coverage",
        headers=headers,
        json={
            "provider_name": "PMSBY Bank Cover",
            "policy_kind": "government_scheme",
            "policy_number_masked": "PMSBY-4410",
            "terms_reference": "PMSBY-2026",
            "official_contact": "1800-110-001",
            "effective_from": "2026-06-01",
            "effective_to": "2027-05-31",
            "coverage_amount": "200000.00",
            "eligibility_note": "Linked savings bank holder",
            "exclusions_reference": "Standard government terms",
            "source_status": "self_reported",
            "duplicate_group_key": "accident_cover",
        },
    )
    assert p2.status_code == 201, p2.text

    p_exp = client.post(
        f"{API}/coverage",
        headers=headers,
        json={
            "provider_name": "Old Health Card",
            "policy_kind": "authorized_partner",
            "policy_number_masked": "OLD-0091",
            "terms_reference": "OLD-2025",
            "official_contact": "support@old-demo.invalid",
            "effective_from": "2025-01-01",
            "effective_to": "2026-06-01",
            "coverage_amount": "50000.00",
            "eligibility_note": "Expired coverage",
            "exclusions_reference": "Expired",
            "source_status": "self_reported",
            "duplicate_group_key": "health_cover",
        },
    )
    assert p_exp.status_code == 201

    inv = client.get(f"{API}/coverage", headers=headers, params={"as_of_date": "2026-12-15"}).json()
    assert len(inv["policies"]) == 3
    statuses = {p["provider_name"]: p["expiry_status"] for p in inv["policies"]}
    assert statuses["Old Health Card"] == "expired"
    assert statuses["QuickBite Group Accident"] == "active"
    assert any("accident_cover" in w for w in inv["duplicate_coverage_warnings"])
    assert all(b["source_status"] == "unverified_benefit" and b["auto_enrolled"] is False for b in inv["benefit_discovery"])
    assert "never guarantees claim approval" in inv["safety_notice"].lower()


def test_claim_consent_gates_idempotency_and_grievance_escalation(client, db_session):
    headers, source, connection = setup_worker(client, "claim-worker")
    other_headers, _, _ = setup_worker(client, "claim-other")
    worker_id = source["worker_id"]

    pol = client.post(
        f"{API}/coverage",
        headers=headers,
        json={
            "provider_name": "CityRide Protection",
            "policy_kind": "platform_employer",
            "policy_number_masked": "CR-1122",
            "terms_reference": "CR-2026",
            "official_contact": "claims@cityride-demo.invalid",
            "effective_from": "2026-01-01",
            "effective_to": "2027-01-01",
            "coverage_amount": "50000.00",
            "eligibility_note": "Active rider",
            "exclusions_reference": "Requires medical bill",
            "source_status": "verified_partner",
            "duplicate_group_key": "accident_cover",
        },
    ).json()

    # Seed an owned FinancialEvidence record
    ev_id = uuid.uuid4()
    ev = FinancialEvidence(
        id=ev_id,
        worker_id=uuid.UUID(worker_id),
        connection_id=uuid.UUID(connection["id"]),
        external_id="ev-claim-1",
        observed_at=datetime.now(timezone.utc),
        content_hash="abc123" + uuid.uuid4().hex,
        sanitized_fields={"amount": "1500.00"},
        provenance="imported",
        parser_version="v1",
        retain_until=datetime(2027, 12, 31, tzinfo=timezone.utc),
    )
    db_session.add(ev)
    db_session.commit()

    # Evidence attached without explicit consent -> 422
    no_ev_consent = client.post(
        f"{API}/claims",
        headers=headers,
        json={
            "policy_id": pol["id"],
            "idempotency_key": "claim-key-1",
            "incident_date": "2026-12-10",
            "claim_type": "minor_injury",
            "claimed_amount": "1500.00",
            "evidence_ids": [str(ev_id)],
            "evidence_consent_confirmed": False,
        },
    )
    assert no_ev_consent.status_code == 422

    # Partner submission without separate consent -> 422
    no_partner_consent = client.post(
        f"{API}/claims",
        headers=headers,
        json={
            "policy_id": pol["id"],
            "idempotency_key": "claim-key-1",
            "incident_date": "2026-12-10",
            "claim_type": "minor_injury",
            "claimed_amount": "1500.00",
            "submit_to_partner": True,
            "partner_submission_consented": False,
        },
    )
    assert no_partner_consent.status_code == 422

    # Valid consented submission
    body = {
        "policy_id": pol["id"],
        "idempotency_key": "claim-key-1",
        "incident_date": "2026-12-10",
        "claim_type": "minor_injury",
        "claimed_amount": "1500.00",
        "evidence_ids": [str(ev_id)],
        "evidence_consent_confirmed": True,
        "submit_to_partner": True,
        "partner_submission_consented": True,
    }
    first = client.post(f"{API}/claims", headers=headers, json=body)
    assert first.status_code == 201, first.text
    claim_id = first.json()["id"]
    assert first.json()["status"] == "partner_review_disabled"
    assert first.json()["provider_mode"] == "sandbox_simulated"

    # Retry with same idempotency_key returns existing claim (200) without duplicate
    replay = client.post(f"{API}/claims", headers=headers, json=body)
    assert replay.status_code == 200
    assert replay.json()["id"] == claim_id
    assert len(client.get(f"{API}/claims", headers=headers).json()) == 1

    # Cross-worker isolation
    assert client.post(f"{API}/claims/{claim_id}/escalate", headers=other_headers).status_code == 404

    # Escalate to grievance
    esc = client.post(f"{API}/claims/{claim_id}/escalate", headers=headers)
    assert esc.status_code == 200
    assert esc.json()["status"] == "escalated_grievance"
    assert esc.json()["grievance_ticket_id"].startswith("CLM-GRV-")
