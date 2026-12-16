"""Phase 24 verification tests: Multilingual journeys (en/kn/hi/ml), ambiguity clarification, and voice flow."""

from decimal import Decimal


def _seed_multilingual_worker(client):
    w = client.post(
        "/api/v1/workers",
        json={"name": "Ananya Rider", "external_auth_id": "p24-ananya", "is_synthetic": True},
    ).json()
    headers = {"Authorization": f"Bearer {w['access_token']}"}
    src = client.post(
        "/api/v1/sources",
        headers=headers,
        json={"source_name": "Zomato", "work_category": "delivery"},
    ).json()
    client.post(
        "/api/v1/earnings",
        headers=headers,
        json={
            "source_id": src["id"],
            "gross_amount": "2400.00",
            "deduction_amount": "150.00",
            "earned_at": "2026-12-10T10:00:00Z",
        },
    )
    client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "category": "Groceries",
            "amount": "450.00",
            "expense_type": "household",
            "spent_at": "2026-12-10T18:00:00Z",
        },
    )
    client.post(
        "/api/v1/reserves",
        headers=headers,
        json={"goal_name": "Emergency Buffer", "target_amount": "5000.00", "current_amount": "4500.00"},
    )
    opts = client.get("/api/v1/settlements/options", headers=headers).json()
    assert opts
    s_resp = client.post(
        "/api/v1/settlements",
        headers={**headers, "Idempotency-Key": "p24-settle-ananya"},
        json={
            "earning_id": opts[0]["earning_id"],
            "expected_amount": "850.00",
            "due_date": "2026-12-13",
        },
    )
    assert s_resp.status_code == 201
    pol = client.post(
        "/api/v1/coverage",
        headers=headers,
        json={
            "provider_name": "Zomato Rider Protect",
            "policy_kind": "platform_employer",
            "policy_number_masked": "ZMT-****8901",
            "terms_reference": "https://official.example/terms",
            "official_contact": "care@official.example",
            "effective_from": "2026-01-01",
            "effective_to": "2026-12-30",
            "coverage_amount": "500000.00",
            "eligibility_note": "Active rider shifts last 30 days",
            "exclusions_reference": "Standard alcohol/reckless exclusions",
            "source_status": "verified_partner",
            "duplicate_group_key": "accident_cover",
        },
    )
    assert pol.status_code == 201
    return headers


def test_multilingual_code_switched_journeys_en_kn_hi_ml(client):
    headers = _seed_multilingual_worker(client)

    # 1. Code-switched Kannada pending payout / settlement dispute check
    kn = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Nanna pending payout status eshtu baki ide?"},
    )
    assert kn.status_code == 200
    kdata = kn.json()
    assert kdata["detected_language"] == "kn"
    assert kdata["supporting_figures"]["pending_settlements_total"] == "850.00 INR"
    assert any(ref.startswith("settlement:") for ref in kdata["evidence_references"])

    # 2. Hindi / Hinglish insurance coverage lookup via voice endpoint
    hi_voice = client.post(
        "/api/v1/voice/utterance",
        headers=headers,
        json={"transcript_text": "Mera bima insurance coverage check karo"},
    )
    assert hi_voice.status_code == 200
    hdata = hi_voice.json()
    assert hdata["detected_language"] == "hi"
    assert hdata["copilot_response"]["supporting_figures"]["insurance_policies_total"] == "1"
    assert any(ref.startswith("policy:") for ref in hdata["copilot_response"]["evidence_references"])

    # 3. Malayalam savings runway lookup (4500 / 450 daily essentials = 10 days grounded)
    ml = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "Ente emergency reserve runway ethra divasam und?"},
    )
    assert ml.status_code == 200
    mdata = ml.json()
    assert mdata["detected_language"] == "ml"
    assert Decimal(mdata["supporting_figures"]["available_reserve"].replace(" INR", "")) == Decimal("4500.00")
    assert "runway:savings_plan" in mdata["evidence_references"]


def test_ambiguous_request_triggers_clarification_without_ledger_write(client):
    headers = _seed_multilingual_worker(client)

    before_earnings = client.get("/api/v1/earnings", headers=headers).json()
    res = client.post(
        "/api/v1/copilot/query",
        headers=headers,
        json={"message": "I earned 500 or 600 today, maybe save it", "language": "hi"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["clarification_needed"] is True
    assert body["requires_confirmation"] is False
    assert "500" in body["reply_text"] and "600" in body["reply_text"]

    after_earnings = client.get("/api/v1/earnings", headers=headers).json()
    assert len(after_earnings) == len(before_earnings)
