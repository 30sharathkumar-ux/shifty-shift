"""Phase 17 tests: Worker-Controlled Income Passport reconciliation, redaction & revocation."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import uuid

from app.models.ledger import IncomePassport
from test_ledger_contracts import API, setup_worker
from test_profitability import ledger_entry


def test_income_passport_reconciliation_review_gate_redaction_and_revocation(client, db_session):
    assert client.get(f"{API}/passport").status_code == 401

    headers, source, _ = setup_worker(client, "passport-worker")
    other_headers, _, _ = setup_worker(client, "passport-other")

    # Post 2 confirmed earnings + 1 work expense
    ledger_entry(client, headers, "earnings", "2026-12-10", "1000.00", source_id=source["id"])
    ledger_entry(client, headers, "earnings", "2026-12-12", "500.00", source_id=source["id"])
    ledger_entry(client, headers, "expenses", "2026-12-12", "200.00")

    preview_resp = client.get(
        f"{API}/passport",
        headers=headers,
        params={"period_start": "2026-12-01", "period_end": "2026-12-15"},
    )
    assert preview_resp.status_code == 200, preview_resp.text
    preview = preview_resp.json()

    # Reconcile strictly against Phase 11 /summary/recorded-activity
    activity = client.get(
        f"{API}/summary/recorded-activity",
        headers=headers,
        params={"start_date": "2026-12-01", "end_date": "2026-12-15"},
    ).json()
    assert Decimal(preview["earned_net"]) == Decimal(activity["earned_income"]["amount"]) == Decimal("1500.00")
    assert Decimal(preview["received_cash"]) == Decimal(activity["received_cash"]["amount"] or "0.00")
    assert Decimal(preview["net_work_earnings"]) == Decimal(activity["net_work_earnings"]["amount"]) == Decimal("1300.00")
    assert preview["is_synthetic"] is True  # local workers created via /workers default to synthetic
    assert "universal worker id" in preview["privacy_notice"].lower()
    assert "raw sms" in preview["privacy_notice"].lower()

    # Must be reviewed by worker before sharing
    unreviewed = client.post(
        f"{API}/passport",
        headers=headers,
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "purpose": "credit_readiness",
            "expires_in_hours": 24,
            "worker_reviewed": False,
        },
    )
    assert unreviewed.status_code == 422

    # Export after worker review
    exported = client.post(
        f"{API}/passport",
        headers=headers,
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "purpose": "credit_readiness",
            "recipient_label": "Partner NBFC",
            "expires_in_hours": 48,
            "worker_reviewed": True,
        },
    )
    assert exported.status_code == 201, exported.text
    exp = exported.json()
    assert "passport-worker" not in exp["plain_text_export"]  # external_auth_id redacted
    assert "Partner NBFC" in exp["plain_text_export"]
    share_token = exp["share_token"]
    passport_id = exp["passport_id"]

    # Shared view requires authentication and works while active
    assert client.get(f"{API}/passport/share/{share_token}").status_code == 401
    shared = client.get(f"{API}/passport/share/{share_token}", headers=other_headers)
    assert shared.status_code == 200, shared.text
    assert shared.json()["passport_id"] == passport_id

    # Cross-worker revocation rejected with 404
    assert client.post(f"{API}/passport/{passport_id}/revoke", headers=other_headers).status_code == 404

    # Owner revokes -> shared view fails with 410 Gone
    revoked = client.post(f"{API}/passport/{passport_id}/revoke", headers=headers)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    assert client.get(f"{API}/passport/share/{share_token}", headers=other_headers).status_code == 410

    # Export a second passport and force expiry -> expired access fails with 410 Gone
    exported2 = client.post(
        f"{API}/passport",
        headers=headers,
        json={
            "period_start": "2026-12-01",
            "period_end": "2026-12-15",
            "purpose": "rental_verification",
            "expires_in_hours": 1,
            "worker_reviewed": True,
        },
    ).json()
    row2 = db_session.get(IncomePassport, uuid.UUID(exported2["passport_id"]))
    row2.expires_at = datetime.now(timezone.utc) - timedelta(minutes=5)
    db_session.commit()
    assert client.get(f"{API}/passport/share/{exported2['share_token']}", headers=other_headers).status_code == 410


def test_synthetic_vs_live_passport_marking(client, db_session):
    from datetime import timedelta
    from app.models.tables import Worker
    from app.services.passport import build_passport_preview

    profiles = client.post(f"{API}/demo/profiles/seed").json()
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}
    pv = client.get(f"{API}/passport", headers=headers).json()
    assert pv["is_synthetic"] is True
    assert pv["overall_verification_status"] == "synthetic_demo"
    assert any("Synthetic demo profile" in d for d in pv["missing_data_disclosures"])

    # Flip worker to non-synthetic and verify service-level live status is distinct
    w = db_session.get(Worker, uuid.UUID(ravi["worker"]["id"]))
    w.is_synthetic = False
    db_session.commit()
    end = date.today()
    pv_live = build_passport_preview(
        db_session, worker=w, start_date=end - timedelta(days=29), end_date=end
    )
    assert pv_live.is_synthetic is False
    assert pv_live.overall_verification_status != "synthetic_demo"
