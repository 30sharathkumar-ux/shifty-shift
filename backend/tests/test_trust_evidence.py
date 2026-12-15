"""TrustLedger acceptance on SQLite and with the disposable PostgreSQL fixture."""

from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select

from app.models.ledger import CanonicalTransaction, FinancialEvidence, TransactionCandidate
from app.services import ingestion, trust_evidence
from test_ingestion import JOBS, db_session, runner, submit
from test_ledger_contracts import API, CANDIDATES, SUMMARY, TRANSACTIONS, decide, ingest, observation, setup_worker

EVIDENCE = API + "/inbox/evidence/"


def details(client, headers, tx_id):
    response = client.get(f"{TRANSACTIONS}/{tx_id}/details", headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_redacted_import_amount_and_explicit_correction(client, runner):
    headers, _, connection = setup_worker(client)
    submit(client, headers, JOBS, {
        "kind": "message", "connection_id": connection["id"],
        "text": "Fuel paid INR 325.51 on 2026-12-13 ref FICTIONAL-8721",
    })
    ingestion.drain(runner)
    row, = client.get(CANDIDATES, headers=headers).json()
    tx_id = decide(client, headers, row)["transaction_id"]
    before = client.get(SUMMARY, headers=headers).json()
    original = details(client, headers, tx_id)
    tx = original["transaction"]
    assert tx["mode"] == "synthetic" and tx["provenance"] == "imported"
    assert tx["verification_status"] == "imported" and tx["review_state"] == "confirmed"
    trace, = original["evidence"]
    assert trace["source_trust"] == "unverified_alert"
    assert trace["amounts"]["amount"] == "325.51"
    assert trace["confidence_band"] in ("supported", "review")
    assert trace["freshness"] == "retained" and trace["connection_status"] == "active"
    assert trace["evidence_id"] == row["evidence_id"]
    assert "FICTIONAL" not in str(original) and "content_hash" not in str(original)

    correction = original["correction"]
    assert "internal_transfer" in correction["classifications"]
    response = client.post(API + "/reconciliation/resolve", headers=headers | {"Idempotency-Key": "correct-work-cost"},
        json={"action": "correct", "candidate_id": correction["candidate_id"], "revision": correction["revision"],
              "classification": "internal_transfer"})
    assert response.status_code == 200, response.text
    after = client.get(SUMMARY, headers=headers).json()
    assert Decimal(before["recorded_work_expenses"]) - Decimal(after["recorded_work_expenses"]) == Decimal("325.51")
    replacement = details(client, headers, response.json()["transaction_id"])
    assert replacement["transaction"]["economic_type"] == "transfer"
    assert replacement["transaction"]["verification_status"] == "imported"
    assert replacement["evidence"][0]["evidence_id"] == trace["evidence_id"]
    previous = details(client, headers, tx_id)
    assert previous["transaction"]["status"] == "voided"
    assert not previous["evidence"][0]["current"]
    assert any(x["classification"] == "internal_transfer" for x in previous["audit"])


def test_direct_csv_trace_and_public_writes_cannot_claim_verification(client, runner):
    headers, source, _ = setup_worker(client)
    earning = {"source_id": source["id"], "gross_amount": "250.01", "earned_at": "2026-12-12T00:00:00+05:30"}
    for verification, provenance in (("partner_verified", "imported"), ("manual", "partner_verified")):
        response = client.post(API + "/earnings", headers=headers, json=earning | {
            "verification_status": verification, "data_provenance": provenance,
        })
        assert response.status_code == 422
    response = client.post(API + "/expenses", headers=headers, json={
        "amount": "5.00", "spent_at": earning["earned_at"], "category": "Fuel",
        "expense_type": "work_related", "data_provenance": "partner_verified",
    })
    assert response.status_code == 422
    response = client.post(API + "/earnings/import/commit", headers=headers, json={
        "source_id": source["id"],
        "csv_content": "date,gross,tip,deduction,reference_id,notes\n2026-12-12,250.01,0.09,0.04,PRIVATE-REF,private memo",
    })
    assert response.status_code == 201, response.text
    tx, = client.get(TRANSACTIONS, headers=headers).json()
    with runner() as db:
        stored = db.get(CanonicalTransaction, UUID(tx["id"]))
        stored.mode = "live"
        db.commit()
    detail = details(client, headers, tx["id"])
    assert detail["original_mode"] == "live"
    assert client.get(TRANSACTIONS, headers=headers).json()[0]["mode"] == "synthetic"
    assert detail["transaction"]["mode"] == "synthetic"
    trace, = detail["evidence"]
    assert trace["source"] == "csv_import" and trace["source_trust"] == "imported_file"
    assert trace["amount_basis"] == "ledger_fields"
    assert trace["amounts"]["gross_amount"] == "250.01" and trace["amounts"]["amount"] == "250.10"
    assert trace["amounts"]["deduction_amount"] == "0.04"
    assert "PRIVATE-REF" not in str(detail) and "private memo" not in str(detail)


def test_removal_is_scoped_audited_idempotent_and_preserves_total(client, runner):
    headers, source, connection = setup_worker(client)
    other, _, _ = setup_worker(client, "trust-other")
    payload = observation(source, connection)
    pending = ingest(client, headers, payload)
    tx = decide(client, headers, pending)["transaction_id"]
    path = EVIDENCE + pending["evidence_id"]
    before = client.get(SUMMARY, headers=headers).json()

    assert client.get(f"{TRANSACTIONS}/{tx}/details", headers=other).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    assert client.post(API + f"/connections/{connection['id']}/revoke", headers=headers).is_success
    assert details(client, headers, tx)["evidence"][0]["connection_status"] == "revoked"
    for _ in range(2):
        assert client.delete(path, headers=headers).status_code == 204
    removed = details(client, headers, tx)
    evidence, = removed["evidence"]
    assert evidence["freshness"] == "deleted" and evidence["amounts"] is None
    assert [item["action"] for item in removed["audit"]].count("evidence_removed") == 1
    assert client.get(f"{TRANSACTIONS}/{tx}/evidence", headers=headers).json() == []
    assert client.get(SUMMARY, headers=headers).json() == before
    with runner() as db:
        stored = db.get(FinancialEvidence, UUID(pending["evidence_id"]))
        assert stored.sanitized_fields == {} and stored.content_hash


def test_expiry_blocks_posting_and_sweep_keeps_deduplication(client, runner):
    headers, _, connection = setup_worker(client)
    payload = {
        "kind": "message", "connection_id": connection["id"],
        "text": "Fuel paid INR 25.17 on 2026-12-13 ref FICTION-CLEANUP",
    }
    submit(client, headers, JOBS, payload)
    ingestion.drain(runner)
    row, = client.get(CANDIDATES, headers=headers).json()
    with runner() as db:
        evidence = db.get(FinancialEvidence, UUID(row["evidence_id"]))
        evidence.observed_at -= timedelta(days=32)
        evidence.retain_until -= timedelta(days=32)
        db.commit()

    expired, = client.get(CANDIDATES, headers=headers).json()
    assert expired["reference"] is None and "extraction" not in expired
    decide(client, headers, row, status=409)
    with runner() as db:
        assert trust_evidence.prune_expired(db) == 1
        assert trust_evidence.prune_expired(db) == 0
        pending = db.scalar(select(TransactionCandidate))
        assert pending.review_state == "rejected"
        assert pending.analysis.snapshot.get("reference") is None
    submit(client, headers, JOBS, payload, "replayed-after-expiry")
    ingestion.drain(runner)
    replay, = client.get(CANDIDATES, headers=headers).json()
    assert replay["id"] == row["id"] and replay["review_state"] == "rejected"
    assert client.get(TRANSACTIONS, headers=headers).json() == []
