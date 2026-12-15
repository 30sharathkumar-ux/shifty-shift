"""API integration tests for onboarding, ledgers, deduplication, and access control."""

from decimal import Decimal


def _onboard(client, external_auth_id: str, name: str):
    resp = client.post(
        "/api/v1/workers",
        json={
            "name": name,
            "external_auth_id": external_auth_id,
            "preferred_language": "kn",
            "categories": [
                {"category": "delivery", "description": "Food delivery"},
                {"category": "driver", "description": "Ride hailing"},
            ],
        },
    )
    assert resp.status_code == 201
    return resp.json()


def test_worker_onboarding_and_duplicate_rejection(client):
    data = _onboard(client, "worker-1", "Ravi")
    assert data["worker"]["external_auth_id"] == "worker-1"
    assert len(data["worker"]["categories"]) == 2
    assert data["access_token"]

    dup = client.post(
        "/api/v1/workers",
        json={"name": "Ravi Dup", "external_auth_id": "worker-1", "preferred_language": "en"},
    )
    assert dup.status_code == 409


def test_multi_source_ledger_provenance_and_deduplication(client):
    onboarded = _onboard(client, "worker-ledger", "Asha")
    headers = {"Authorization": f"Bearer {onboarded['access_token']}"}

    src1 = client.post(
        "/api/v1/sources",
        headers=headers,
        json={"source_name": "QuickBite", "work_category": "delivery", "connection_type": "manual"},
    )
    assert src1.status_code == 201
    source_id = src1.json()["id"]

    # Manual provenance cannot claim partner_verified status
    bad_prov = client.post(
        "/api/v1/earnings",
        headers=headers,
        json={
            "source_id": source_id,
            "gross_amount": "500.00",
            "currency": "INR",
            "earned_at": "2026-12-10T18:00:00Z",
            "verification_status": "partner_verified",
            "data_provenance": "manual",
        },
    )
    assert bad_prov.status_code == 422

    # Valid earning with reference_id
    e1 = client.post(
        "/api/v1/earnings",
        headers=headers,
        json={
            "source_id": source_id,
            "gross_amount": "900.00",
            "incentive_amount": "100.00",
            "tip_amount": "50.00",
            "deduction_amount": "50.00",
            "currency": "INR",
            "earned_at": "2026-12-10T18:00:00Z",
            "reference_id": "REF-1001",
            "verification_status": "manual",
            "data_provenance": "manual",
        },
    )
    assert e1.status_code == 201

    # Duplicate reference_id for same worker + source rejected
    dup_e = client.post(
        "/api/v1/earnings",
        headers=headers,
        json={
            "source_id": source_id,
            "gross_amount": "900.00",
            "currency": "INR",
            "earned_at": "2026-12-10T18:00:00Z",
            "reference_id": "REF-1001",
            "verification_status": "manual",
            "data_provenance": "manual",
        },
    )
    assert dup_e.status_code == 409

    # Record work expense & household expense separately
    w_exp = client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "category": "Fuel",
            "amount": "180.00",
            "currency": "INR",
            "expense_type": "work_related",
            "spent_at": "2026-12-10T20:00:00Z",
        },
    )
    assert w_exp.status_code == 201

    h_exp = client.post(
        "/api/v1/expenses",
        headers=headers,
        json={
            "category": "Groceries",
            "amount": "220.00",
            "currency": "INR",
            "expense_type": "household",
            "spent_at": "2026-12-10T21:00:00Z",
        },
    )
    assert h_exp.status_code == 201

    summary_resp = client.get("/api/v1/summary/net-earnings", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert Decimal(summary["gross_recorded_income"]) == Decimal("1050.00")
    assert Decimal(summary["platform_deductions"]) == Decimal("50.00")
    assert Decimal(summary["recorded_work_expenses"]) == Decimal("180.00")
    assert Decimal(summary["net_work_earnings"]) == Decimal("820.00")
    assert Decimal(summary["recorded_household_expenses"]) == Decimal("220.00")


def test_strict_access_control_between_workers(client):
    # Unauthenticated request rejected
    assert client.get("/api/v1/workers/me").status_code == 401

    worker_a = _onboard(client, "worker-a", "Worker A")
    worker_b = _onboard(client, "worker-b", "Worker B")
    headers_a = {"Authorization": f"Bearer {worker_a['access_token']}"}
    headers_b = {"Authorization": f"Bearer {worker_b['access_token']}"}

    src_a = client.post(
        "/api/v1/sources",
        headers=headers_a,
        json={"source_name": "Source A", "work_category": "delivery"},
    ).json()

    earning_a = client.post(
        "/api/v1/earnings",
        headers=headers_a,
        json={
            "source_id": src_a["id"],
            "gross_amount": "400.00",
            "currency": "INR",
            "earned_at": "2026-12-11T12:00:00Z",
        },
    ).json()

    expense_a = client.post(
        "/api/v1/expenses",
        headers=headers_a,
        json={
            "category": "Fuel",
            "amount": "100.00",
            "currency": "INR",
            "expense_type": "work_related",
            "spent_at": "2026-12-11T13:00:00Z",
        },
    ).json()

    # Worker B cannot inspect Worker A's profile, source, earning, expense, or add to A's source
    assert client.get(f"/api/v1/workers/{worker_a['worker']['id']}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/sources/{src_a['id']}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/earnings/{earning_a['id']}", headers=headers_b).status_code == 403
    assert client.get(f"/api/v1/expenses/{expense_a['id']}", headers=headers_b).status_code == 403
    assert (
        client.post(
            "/api/v1/earnings",
            headers=headers_b,
            json={
                "source_id": src_a["id"],
                "gross_amount": "100.00",
                "currency": "INR",
                "earned_at": "2026-12-11T14:00:00Z",
            },
        ).status_code
        == 403
    )
