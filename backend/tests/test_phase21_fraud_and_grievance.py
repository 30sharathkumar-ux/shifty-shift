"""Phase 21 tests: Defensive ScamShield Benchmark, Persistent Grievance Cases & Trust Dashboard."""

from datetime import datetime, timezone
import uuid

from app.models.ledger import FinancialEvidence
from app.services.scamshield import analyze_suspicious_message, evaluate_scamshield_benchmark
from test_ledger_contracts import API, setup_worker


def test_scamshield_benign_suspicious_benchmark_and_no_secret_echo():
    cases = [
        ("URGENT: Your Paytm KYC officer says pay ₹10 to unblock at https://bit.ly/verify", True),
        ("Fake UTR alert: click link to claim ₹500 cashback https://tinyurl.com/abc", True),
        ("Share OTP 482910 or UPI PIN immediately to avoid suspension", True),
        ("QuickBite weekly payout ₹4,120.00 credited to linked bank account", False),
        ("Reminder: Two-wheeler EMI of ₹1,400 due on Friday", False),
    ]
    metrics = evaluate_scamshield_benchmark(cases)
    assert metrics["total"] == 5
    assert metrics["true_positives"] == 3
    assert metrics["false_negatives"] == 0
    assert metrics["false_positives"] == 0

    # Benign message NEVER labeled guaranteed safe
    benign = analyze_suspicious_message("QuickBite weekly payout ₹4,120.00 credited")
    assert benign.is_guaranteed_safe is False
    assert "cannot guarantee" in benign.disclaimer.lower()

    # OTP digits redacted in matched_evidence
    otp_res = analyze_suspicious_message("Please share your OTP 994411 now")
    assert all("994411" not in ind.matched_evidence for ind in otp_res.indicators)


def test_persistent_grievance_cases_evidence_linkage_and_escalation(client, db_session):
    assert client.get(f"{API}/trust/dashboard").status_code == 401

    headers, source, connection = setup_worker(client, "trust-worker")
    other_headers, _, _ = setup_worker(client, "trust-other")
    worker_id = source["worker_id"]

    ev_id = uuid.uuid4()
    ev = FinancialEvidence(
        id=ev_id,
        worker_id=uuid.UUID(worker_id),
        connection_id=uuid.UUID(connection["id"]),
        external_id="ev-trust-1",
        observed_at=datetime.now(timezone.utc),
        content_hash="trust" + uuid.uuid4().hex,
        sanitized_fields={"amount": "10.00"},
        provenance="imported",
        parser_version="v1",
        retain_until=datetime(2027, 12, 31, tzinfo=timezone.utc),
    )
    db_session.add(ev)
    db_session.commit()

    # Foreign evidence rejected
    assert (
        client.post(
            f"{API}/trust/cases",
            headers=other_headers,
            json={
                "category": "scam_report",
                "subject": "Fake unblock fee",
                "responsible_institution": "NPCI / Cybercrime 1930",
                "evidence_ids": [str(ev_id)],
            },
        ).status_code
        == 404
    )

    opened = client.post(
        f"{API}/trust/cases",
        headers=headers,
        json={
            "category": "scam_report",
            "subject": "Suspicious ₹10 unblock collect link",
            "responsible_institution": "NPCI / Cybercrime 1930",
            "evidence_ids": [str(ev_id)],
        },
    )
    assert opened.status_code == 201, opened.text
    case_id = opened.json()["id"]
    assert opened.json()["status"] == "open_under_review"
    assert opened.json()["evidence_ids"] == [str(ev_id)]

    # Escalation requires worker confirmation
    assert (
        client.post(
            f"{API}/trust/cases/{case_id}/escalate",
            headers=headers,
            json={"worker_confirmed": False, "authorized_channel": "1930"},
        ).status_code
        == 422
    )
    esc = client.post(
        f"{API}/trust/cases/{case_id}/escalate",
        headers=headers,
        json={"worker_confirmed": True, "authorized_channel": "https://cybercrime.gov.in / 1930"},
    )
    assert esc.status_code == 200
    assert esc.json()["status"] == "external_escalation_confirmed"
    assert esc.json()["external_report_confirmed"] is True

    # Cannot mark resolved without verified_by_institution
    assert (
        client.post(
            f"{API}/trust/cases/{case_id}/verify-resolution",
            headers=headers,
            json={"verified_by_institution": False, "resolution_note": "Pending"},
        ).status_code
        == 422
    )
    res = client.post(
        f"{API}/trust/cases/{case_id}/verify-resolution",
        headers=headers,
        json={"verified_by_institution": True, "resolution_note": "Blocked collect handle per bank confirmation"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "verified_resolved"

    dash = client.get(f"{API}/trust/dashboard", headers=headers).json()
    assert dash["verified_resolved_cases_count"] == 1
    assert dash["open_cases_count"] == 0
    assert len(dash["official_escalation_channels"]) >= 2
