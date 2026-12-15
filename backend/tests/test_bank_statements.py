"""Synthetic statement and Account Aggregator contracts on SQLite and PostgreSQL."""

from collections import Counter
from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import select, update

from app.integrations.account_aggregator import MockDepositProvider
from app.integrations.connectors import TransientFailure
from app.models.ledger import DataConnection, FinancialEvidence, IngestionJob
from app.models.tables import utcnow
from app.services import ingestion
from test_ingestion import db_session, due, runner, submit
from test_ledger_contracts import API, CANDIDATES, TRANSACTIONS, decide, setup_worker
from test_shared_documents import text_pdf

BANK = API + "/bank"
PERIOD = {"from_date": "2026-12-01", "to_date": "2026-12-31"}
HEADER = "Transaction Date,Value Date,Narration,Reference,Debit,Credit,Balance,Available Balance"
ACCOUNT = "Account: DEMO-INDIA-SAVINGS ****4455"
WORK = "10/12/2026,11/12/2026,Delivery fuel,WORK01,49.95,,950.10,940.10"
PAYOUT = "11/12/2026,11/12/2026,QuickBite delivery payout,PAY01,,850.25,1800.35,1780.35"
REFUND = "12/12/2026,12/12/2026,Store refund,REF01,,49.95,1850.30,1850.30"
OTHER = "12/12/2026,12/12/2026,Groceries,EXP01,49.95,,1800.35,1800.35"


def upload(*rows, opening=None, closing=None, pdf=False):
    lines = [ACCOUNT]
    if opening is not None:
        lines.append("Opening balance: " + opening)
    lines.append(HEADER)
    lines.extend(rows)
    if closing is not None:
        lines.append("Closing balance: " + closing)
    if pdf:
        return {"file": ("statement.pdf", text_pdf("\n".join(line.replace(",", "|") for line in lines)), "application/pdf")}
    return {"file": ("statement.csv", "\n".join(lines).encode(), "text/csv")}


def consent(client, headers, channel="bank_statement", period=PERIOD):
    response = client.post(f"{BANK}/connections/{channel}", headers=headers, json=period)
    assert response.status_code == 200, response.text
    return response.json()


def stage(client, headers, files):
    response = client.post(BANK + "/statements/preview", headers=headers, files=files)
    assert response.status_code == 200, response.text
    return response.json()


def queue(client, headers, connection, files, key="statement", status=202, *, fingerprint=None):
    if fingerprint is None:
        fingerprint = stage(client, headers, files)["fingerprint"]
    response = client.post(
        BANK + "/statements/queue", files=files,
        data={"connection_id": connection, "fingerprint": fingerprint},
        headers=headers | {"Idempotency-Key": key},
    )
    assert response.status_code == status, response.text
    return response.json()


def test_exact_balances_overlap_replay_and_distinct_equal_amounts(client, runner):
    headers, _, _ = setup_worker(client)
    connection = consent(client, headers)["connection"]["id"]
    first = upload(WORK, PAYOUT, opening="1,000.05", closing="1800.35")
    second = upload(PAYOUT, REFUND, OTHER, opening="950.10", closing="1800.35", pdf=True)
    result = stage(client, headers, first)
    assert result["balance_status"] == "verified"
    assert result["total_credits"] == "850.25" and result["total_debits"] == "49.95"
    assert result["masked_account"] == "****4455"
    assert result["rows"][0]["transaction_date"] == "2026-12-10"
    assert result["rows"][0]["value_date"] == "2026-12-11"
    assert result["rows"][0]["available_balance"] == "940.10"
    job = queue(client, headers, connection, first)
    assert queue(client, headers, connection, first)["id"] == job["id"]
    queue(client, headers, connection, second, key="overlap")
    ingestion.drain(runner)
    rows = client.get(CANDIDATES, headers=headers).json()
    assert len(rows) == 4
    assert Counter(row["economic_type"] for row in rows) == {"expense": 2, "refund": 1, "payout_receipt": 1}
    assert client.get(TRANSACTIONS, headers=headers).json() == []
    for row in rows:
        assert row["bank"]["origin"] == "uploaded_statement"
        decide(client, headers, row)
    ledger = client.get(TRANSACTIONS, headers=headers).json()
    payout, = [row for row in ledger if row["economic_type"] == "payout_receipt"]
    assert payout["received_at"] is not None and payout["payout_at"] is None
    assert payout["projection"] is None
    assert payout["verification_status"] == "imported"
    assert client.get(API + "/earnings", headers=headers).json() == []
    expenses = client.get(API + "/expenses", headers=headers).json()
    assert {row["expense_type"] for row in expenses} == {"household", "work_related"}
    assert sum(Decimal(row["amount"]) for row in expenses) == Decimal("99.90")
    assert client.post(f"{API}/connections/{connection}/revoke", headers=headers).is_success
    replacement = consent(client, headers)["connection"]["id"]
    assert replacement != connection
    queue(client, headers, replacement, second, key="renewed")
    ingestion.drain(runner)
    assert client.get(TRANSACTIONS, headers=headers).json() == ledger


def test_malformed_private_missing_reference_and_inconsistent_statements(client):
    headers, _, _ = setup_worker(client)
    connection = consent(client, headers)["connection"]["id"]
    for files in (
        upload(WORK.replace("49.95", "49.951")),
        upload(WORK.replace("10/12/2026", "31/02/2026")),
        upload(WORK.replace("WORK01", "")),
        upload(WORK.replace("Delivery fuel", "OTP 558821")),
        upload(WORK, WORK),
        {"file": ("fake.pdf", b"%PDF-1.7\nmalformed", "application/pdf")},
    ):
        assert client.post(BANK + "/statements/preview", headers=headers, files=files).status_code == 422
    too_large = {"file": ("large.csv", b"x" * 65537, "text/csv")}
    assert client.post(BANK + "/statements/preview", headers=headers, files=too_large).status_code == 413
    inconsistent = upload(WORK, opening="1000.05", closing="950.11")
    assert stage(client, headers, inconsistent)["balance_status"] == "inconsistent"
    queue(client, headers, connection, inconsistent, status=422)
    queue(client, headers, connection, upload(WORK), status=409, fingerprint="0" * 64)
    queue(client, headers, connection, upload(WORK.replace("12/2026", "11/2026")), status=422)
    assert client.get(API + "/inbox/jobs", headers=headers).json() == []


def test_classification_and_private_description_redaction(client, runner):
    headers, _, _ = setup_worker(client)
    connection = consent(client, headers)["connection"]["id"]
    files = upload(
        "10/12/2026,,Self transfer,MOVE01,10.01,,,",
        "10/12/2026,,Loan disbursement,LOAN01,,1001.25,,",
        "10/12/2026,,Loan repayment,LOAN02,1.25,,,",
        "10/12/2026,,Reversal,LOAN02,,1.25,,",
        "10/12/2026,,Unknown fixture 9876543210,MISC01,1.00,,,",
        "10/12/2026,,Expected delivery payout,PENDING01,,850.25,,",
    )
    result = stage(client, headers, files)
    assert [row["economic_type"] for row in result["rows"]] == [
        "transfer", "loan_proceeds", "loan_repayment", "reversal", "unknown", "unknown",
    ]
    assert "9876543210" not in str(result)
    queue(client, headers, connection, files)
    ingestion.drain(runner)
    for row in client.get(CANDIDATES, headers=headers).json():
        decide(client, headers, row, status=409 if row["economic_type"] == "unknown" else 200)
    assert client.get(API + "/expenses", headers=headers).json() == []


def test_interrupted_batch_rolls_back_and_material_conflict_is_atomic(client, runner, db_session, monkeypatch):
    headers, _, _ = setup_worker(client)
    connection = consent(client, headers)["connection"]["id"]
    files = upload(WORK, PAYOUT)
    queue(client, headers, connection, files)
    original = ingestion.inbox.ingest

    def interrupted(db, worker, event, *args, **kwargs):
        if event.reference == "PAY01":
            raise TransientFailure()
        return original(db, worker, event, *args, **kwargs)

    monkeypatch.setattr(ingestion.inbox, "ingest", interrupted)
    assert ingestion.run_one(runner)
    assert db_session.scalar(select(FinancialEvidence)) is None
    job = db_session.scalar(select(IngestionJob))
    assert job.status == "retry" and "Account:" not in str(job.payload)
    monkeypatch.setattr(ingestion.inbox, "ingest", original)
    due(db_session)
    assert ingestion.run_one(runner)
    changed = PAYOUT.replace("850.25", "850.26").replace("1800.35", "1800.36")
    queue(client, headers, connection, upload(WORK.replace("WORK01", "WORK02"), changed), key="changed")
    ingestion.drain(runner)
    assert len(client.get(CANDIDATES, headers=headers).json()) == 2
    assert any(row["error_category"] == "conflict" for row in client.get(API + "/inbox/jobs", headers=headers).json())


def test_statement_worker_isolation_and_revocation(client, runner):
    owner, _, _ = setup_worker(client)
    other, _, _ = setup_worker(client, "bank-other")
    access = consent(client, owner)
    connection = access["connection"]["id"]
    consent_id = access["connection"]["consent_id"]
    files = upload(WORK)
    queue(client, other, connection, files, status=404)
    assert client.get(BANK + "/connections/bank_statement", headers=other).json() is None
    queue(client, owner, connection, files)
    ingestion.drain(runner)
    candidate, = client.get(CANDIDATES, headers=owner).json()
    assert client.get(CANDIDATES + f"?connection_id={connection}", headers=other).json() == []
    decide(client, other, candidate, status=404)
    queue(client, owner, connection, upload(OTHER), key="queued-late")
    assert client.post(f"{API}/consent/{consent_id}/revoke", headers=owner).is_success
    assert client.post(f"{API}/consent/{consent_id}/grant", headers=owner).status_code == 409
    assert not ingestion.run_one(runner)
    decide(client, owner, candidate, status=409)
    queue(client, owner, connection, files, key="revoked", status=409)


def test_simulated_aa_consent_partial_availability_replay_and_expiry(client, runner, db_session):
    owner, _, _ = setup_worker(client)
    other, _, _ = setup_worker(client, "aa-other")
    pending = consent(client, owner, "aa_fixture")
    assert pending["consent_status"] == "pending"
    connection = pending["connection"]["id"]
    sync = f"{API}/connections/{connection}/sync"
    approve = f"{BANK}/mock-consents/{connection}/approve"
    submit(client, owner, sync, {}, status=409)
    assert client.post(approve, headers=other).status_code == 404
    assert client.post(approve, headers=owner).json()["consent_status"] == "granted"
    submit(client, owner, sync, {}, "page-one")
    submit(client, owner, sync, {}, "page-one-overlap")
    ingestion.drain(runner)
    assert client.get(BANK + "/connections/aa_fixture", headers=owner).json()["availability"] == "partial"
    rows = client.get(CANDIDATES, headers=owner).json()
    assert len(rows) == 1 and rows[0]["bank"]["origin"] == "simulated_aa"
    submit(client, owner, sync, {}, "page-two")
    ingestion.drain(runner)
    assert client.get(BANK + "/connections/aa_fixture", headers=owner).json()["availability"] == "complete"
    assert len(client.get(CANDIDATES, headers=owner).json()) == 2
    db_session.execute(update(DataConnection).where(DataConnection.provider == "aa_fixture")
                       .values(expires_at=utcnow() - timedelta(seconds=1)))
    db_session.commit()
    assert client.get(BANK + "/connections/aa_fixture", headers=owner).json()["consent_status"] == "expired"
    submit(client, owner, sync, {}, "expired", 409)
    decide(client, owner, rows[0], status=409)


@pytest.mark.parametrize("problem", ["owner", "date", "revocation"])
def test_mock_provider_binding_and_revoked_queued_collection(client, runner, monkeypatch, problem):
    owner, _, _ = setup_worker(client)
    connection = consent(client, owner, "aa_fixture")["connection"]
    assert client.post(f"{BANK}/mock-consents/{connection['id']}/approve", headers=owner).is_success
    sync = f"{API}/connections/{connection['id']}/sync"
    original = MockDepositProvider.fetch
    calls = []

    def wrong_response(self, grant, cursor):
        calls.append(grant.id)
        response = original(self, grant, cursor)
        if problem == "owner":
            return response.model_copy(update={"worker_id": uuid4()})
        row, = response.rows
        return response.model_copy(update={"rows": [row.model_copy(update={
            "transaction_date": grant.from_date - timedelta(days=1),
        })]})

    monkeypatch.setattr(MockDepositProvider, "fetch", wrong_response)
    submit(client, owner, sync, {})
    if problem == "revocation":
        assert client.post(f"{API}/consent/{connection['consent_id']}/revoke", headers=owner).is_success
        submit(client, owner, sync, {}, "after-revoke", 409)
    ingestion.drain(runner)
    assert not client.get(CANDIDATES, headers=owner).json()
    assert bool(calls) == (problem != "revocation")
    job, = client.get(API + "/inbox/jobs", headers=owner).json()
    assert job["status"] == ("cancelled" if problem == "revocation" else "dead_letter")
