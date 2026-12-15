"""Phase 02 contracts against authenticated, independent synthetic workers."""

from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
from uuid import UUID

import pytest
from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.ledger import (
    CanonicalTransaction, DataConnection, FinancialEvidence, LedgerProjection, TransactionCandidate,
)
from app.models.tables import Earning, Expense, Worker, utcnow
from app.schemas.ledger import CandidateReview
from app.services import inbox
from scripts.ledger_fixtures import OUTPUT, examples

API = "/api/v1"
IMPORT = API + "/inbox/imports"
CANDIDATES = API + "/inbox/candidates"
TRANSACTIONS = API + "/transactions"
CONNECTIONS = API + "/connections"
SUMMARY = API + "/summary/net-earnings"
INSTANT = "2026-12-14T00:00:00+05:30"


def test_published_contract_examples_are_current():
    assert json.loads(OUTPUT.read_text(encoding="utf-8")) == examples()


def setup_worker(client, label="ledger-one"):
    login = client.post(API + "/workers", json={"external_auth_id": label}).json()
    headers = {"Authorization": "Bearer " + login["access_token"]}
    source = client.post(API + "/sources", headers=headers, json={
        "source_name": "Fictional", "work_category": "delivery",
    }).json()
    consent = client.get(API + "/consent", headers=headers).json()[0]
    payload = {"provider": "synthetic", "scope": "fixture_import", "consent_id": consent["id"]}
    connected = client.post(CONNECTIONS, headers=headers, json=payload)
    assert connected.status_code == 200, connected.text
    assert client.post(CONNECTIONS, headers=headers, json=payload).json() == connected.json()
    return headers, source, connected.json()


def observation(source, connection, **changes):
    return {
        "schema_version": 1, "connection_id": connection["id"], "source_id": source["id"],
        "external_id": "fixture-001", "amount": "850.00", "currency": "INR",
        "direction": "credit", "economic_type": "earning", "occurred_at": INSTANT,
        "masked_account": "****0123", "reference": "DEMO-001",
    } | changes


def ingest(client, headers, data, key="import-one", status=200):
    response = client.post(IMPORT, headers=headers | {"Idempotency-Key": key}, json=data)
    assert response.status_code == status, response.text
    return response.json()


def decide(client, headers, candidate, decision="confirm", version=1, status=200):
    response = client.post(f"{CANDIDATES}/{candidate['id']}/review", headers=headers,
                           json={"decision": decision, "version": version})
    assert response.status_code == status, response.text
    return response.json()


def test_payout_receipt_and_retries_never_double_count(client):
    headers, source, connection = setup_worker(client)
    before = client.get(SUMMARY, headers=headers).json()
    data = observation(source, connection)
    initial = ingest(client, headers, data)
    assert initial["review_state"] == "pending" and initial["transaction_id"] is None
    assert initial["amount"] == "850.00" and initial["occurred_at"] == "2026-12-13T18:30:00Z"
    assert initial == ingest(client, headers, data | {"occurred_at": initial["occurred_at"]})
    assert initial == ingest(client, headers, data, "new-key")
    ingest(client, headers, data | {"amount": "851.00"}, status=409)
    ingest(client, headers, data | {"amount": "851.00"}, "another", status=409)
    assert client.get(SUMMARY, headers=headers).json() == before
    decide(client, headers, initial, version=2, status=409)
    confirmed = decide(client, headers, initial)
    assert confirmed["version"] == 2 and confirmed["review_state"] == "confirmed"
    assert confirmed == decide(client, headers, initial) == ingest(client, headers, data)
    decide(client, headers, initial, "reject", status=409)
    summary = client.get(SUMMARY, headers=headers).json()
    assert summary != before
    receipt = ingest(client, headers, data | {
        "external_id": "receipt-001", "source_id": None, "economic_type": "payout_receipt",
    }, "receipt")
    decide(client, headers, receipt)
    assert client.get(SUMMARY, headers=headers).json() == summary
    assert len(client.get(API + "/earnings", headers=headers).json()) == 1
    query = "?start_date=2026-12-14&end_date=2026-12-14&provenance=imported"
    rows = {r["economic_type"]: r for r in client.get(TRANSACTIONS + query, headers=headers).json()}
    assert set(rows) == {"earning", "payout_receipt"}
    assert rows["earning"]["received_at"] is None
    assert rows["earning"]["amount"] == "850.00"
    assert rows["payout_receipt"]["projection"] is None
    assert rows["payout_receipt"]["received_at"] == initial["occurred_at"]
    assert client.get(TRANSACTIONS + "?end_date=2026-12-13", headers=headers).json() == []
    assert client.get(CANDIDATES + "?review_state=pending", headers=headers).json() == []
    tx = confirmed["transaction_id"]
    evidence = client.get(f"{TRANSACTIONS}/{tx}/evidence", headers=headers).json()
    assert evidence[0]["id"] == initial["evidence_id"]
    assert set(evidence[0]) == {"schema_version", "id", "connection_id", "observed_at",
                               "provenance", "parser_version", "retain_until", "sanitized_fields"}
    assert evidence[0]["sanitized_fields"] == {"direction": "credit", "economic_type": "earning"}
    earning = rows["earning"]["projection"]["earning_id"]
    assert client.delete(f"{API}/earnings/{earning}", headers=headers).is_success
    voided = client.get(TRANSACTIONS + "?status=voided", headers=headers).json()
    assert voided[0]["id"] == tx and voided[0]["projection"] is None and voided[0]["voided_at"]
    assert decide(client, headers, initial) == confirmed
    assert client.get(SUMMARY, headers=headers).json() == before


def test_ownership_enforced_by_api_and_database(client, db_session):
    a, source, conn = setup_worker(client)
    b, other, second = setup_worker(client, "ledger-two")
    data = observation(source, conn)
    candidate = ingest(client, a, data)
    ingest(client, b, data, status=404)
    ingest(client, b, observation(source, second), status=404)
    assert client.post(CONNECTIONS, headers=b, json={
        "provider": "synthetic", "scope": "fixture_import", "consent_id": conn["consent_id"],
    }).status_code == 404
    assert client.post(f"{CONNECTIONS}/{conn['id']}/revoke", headers=b).status_code == 404
    assert client.get(CANDIDATES, headers=b).json() == []
    decide(client, b, candidate, status=404)
    confirmed = decide(client, a, candidate)
    assert client.get(TRANSACTIONS, headers=b).json() == []
    assert client.get(f"{TRANSACTIONS}/{confirmed['transaction_id']}/evidence", headers=b).status_code == 404
    other_candidate = ingest(client, b, observation(other, second))
    other_tx = decide(client, b, other_candidate)["transaction_id"]
    # The same request key and external ID can be used independently by each worker.
    wrong = UUID(other["worker_id"])
    for table, field, value in (
        (DataConnection, "consent_id", UUID(second["consent_id"])),
        (FinancialEvidence, "connection_id", UUID(second["id"])),
        (TransactionCandidate, "source_id", UUID(other["id"])),
        (TransactionCandidate, "transaction_id", UUID(other_tx)),
        (CanonicalTransaction, "source_id", UUID(other["id"])),
        (LedgerProjection, "worker_id", wrong),
    ):
        with pytest.raises(IntegrityError):
            db_session.execute(update(table).where(table.worker_id != wrong).values({field: value}))
        db_session.rollback()


def test_validation_classification_and_consent_revocation(client):
    headers, source, conn = setup_worker(client)
    data = observation(source, conn)
    assert client.post(IMPORT, headers=headers, json=data).status_code == 422
    for changes in ({"amount": 850.0}, {"amount": "0.00"}, {"amount": "1.001"},
                    {"currency": "USD"}, {"occurred_at": "2026-12-13T18:30:00"},
                    {"masked_account": "12345678"}, {"schema_version": 2}, {"schema_version": True},
                    {"occurred_at": 1234}, {"occurred_at": "9999-12-31T23:59:59Z"},
                    {"raw_message": "excluded"}, {"direction": "debit"}):
        ingest(client, headers, data | changes, status=422)
    unknown = ingest(client, headers, data | {"source_id": None, "economic_type": "unknown"})
    decide(client, headers, unknown, status=409)
    assert decide(client, headers, unknown, "reject")["review_state"] == "rejected"
    decide(client, headers, unknown, status=409)
    pending = ingest(client, headers, data | {"external_id": "fixture-2"}, "pending")
    assert client.post(f"{API}/consent/{conn['consent_id']}/revoke", headers=headers).is_success
    assert client.get(CONNECTIONS, headers=headers).json()[0]["status"] == "revoked"
    assert client.post(f"{API}/consent/{conn['consent_id']}/grant", headers=headers).is_success
    decide(client, headers, pending, status=409)
    ingest(client, headers, data, "next", 409)
    assert decide(client, headers, pending, "reject")["review_state"] == "rejected"
    assert client.get(TRANSACTIONS, headers=headers).json() == []


def test_concurrent_expense_confirmation_and_retention(client, db_session):
    headers, source, conn = setup_worker(client)
    data = observation(source, conn, source_id=None, direction="debit", economic_type="expense",
                       expense_type="work_related", category="fuel")
    candidate = ingest(client, headers, data)
    engine = db_session.get_bind()
    def confirm(_):
        with Session(engine, autoflush=False) as db, inbox.mutation(db):
            worker = db.get(Worker, UUID(source["worker_id"]))
            return inbox.review(db, worker, UUID(candidate["id"]),
                                CandidateReview(decision="confirm", version=1)).transaction_id
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = pool.map(confirm, range(2))
    assert first == second and first
    rows = client.get(TRANSACTIONS + "?category=fuel&limit=1", headers=headers).json()
    assert rows[0]["projection"]["expense_id"]
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 1
    assert db_session.scalar(select(func.count()).select_from(CanonicalTransaction)) == 1
    db_session.execute(update(FinancialEvidence).values(
        observed_at=utcnow() - timedelta(days=31), retain_until=utcnow() - timedelta(days=1),
    ))
    db_session.commit()
    assert client.get(f"{TRANSACTIONS}/{first}/evidence", headers=headers).json() == []
    assert client.post(f"{CONNECTIONS}/{conn['id']}/revoke", headers=headers).json()["status"] == "revoked"
    ingest(client, headers, data, status=409)


def test_legacy_writers_share_operation_and_projection_rules(client, db_session):
    headers, source, conn = setup_worker(client)
    expense = {"category": "fuel", "expense_type": "work_related", "amount": "1.23", "spent_at": INSTANT}
    earning = {"source_id": source["id"], "gross_amount": "10.00", "earned_at": INSTANT}
    requests = {
        "/earnings": earning, "/expenses": expense,
        "/earnings/import/commit": {
            "confirmed": True, "source_id": source["id"],
            "csv_content": "date,gross_amount\n2026-12-09,123.45\n",
        },
        "/copilot/confirm-entries": {
            "confirmed": True, "earnings": [earning | {"source_name": "Fictional"}], "expenses": [expense],
        },
    }
    for index, (path, payload) in enumerate(requests.items()):
        auth = headers | {"Idempotency-Key": f"operation-{index}"}
        first = client.post(API + path, headers=auth, json=payload)
        assert first.is_success, first.text
        second = client.post(API + path, headers=auth, json=payload)
        assert first.json() == second.json()
    assert db_session.scalar(select(func.count()).select_from(LedgerProjection)) == 5
    assert db_session.scalar(select(func.count()).select_from(CanonicalTransaction)) == 5
    assert db_session.scalar(select(func.count()).select_from(Earning)) == 3
    assert db_session.scalar(select(func.count()).select_from(Expense)) == 2
    assert client.post(API + "/expenses", headers=auth, json=expense).status_code == 409
    item = client.get(API + "/expenses", headers=headers).json()[0]
    assert client.delete(f"{API}/expenses/{item['id']}", headers=headers).is_success
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 4


def test_duplicate_reference_rolls_back_review_and_posting(client, db_session):
    headers, source, conn = setup_worker(client)
    data = observation(source, conn)
    decide(client, headers, ingest(client, headers, data))
    conflict = ingest(client, headers, data | {"external_id": "other"}, "other")
    decide(client, headers, conflict, status=409)
    assert client.get(CANDIDATES + "?review_state=pending", headers=headers).json() == [conflict]
    assert db_session.scalar(select(func.count()).select_from(CanonicalTransaction)) == 1
    assert db_session.scalar(select(func.count()).select_from(Earning)) == 1
