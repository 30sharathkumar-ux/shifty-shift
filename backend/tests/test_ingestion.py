"""Durable queue integration tests using the real API and independent worker sessions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import os
from threading import Barrier, Event
from time import monotonic, sleep
from uuid import uuid4

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.orm import Session, sessionmaker

from app.models.ledger import IngestionJob as Job, FinancialEvidence, TransactionCandidate
from app.models.tables import AuditEvent, Expense, Worker, utcnow
from app.schemas.ledger import CandidateReview
from app.services import ingestion
from app.integrations.connectors import SyntheticConnector, TransientFailure
from test_ledger_contracts import API, CANDIDATES, CONNECTIONS, setup_worker, decide

JOBS = API + "/inbox/jobs"
MESSAGE = "Fuel paid INR 325.50 on 2026-12-13 ref demo-03"


@pytest.fixture
def db_session(db_session):
    """Opt into a fresh, fully migrated PostgreSQL database per queue test."""
    url = os.getenv("SHIFT_TEST_POSTGRES")
    if not url:
        yield db_session
        return
    admin = create_engine(url, isolation_level="AUTOCOMMIT")
    assert admin.dialect.name == "postgresql"
    name = "queue_" + uuid4().hex
    with admin.connect() as connection:
        connection.exec_driver_sql(f"CREATE DATABASE {name}")
        engine = create_engine(admin.url.set(database=name))
        try:
            config = Config("alembic.ini")
            config.set_main_option("sqlalchemy.url", engine.url.render_as_string(hide_password=False).replace("%", "%%"))
            command.upgrade(config, "head")
            command.check(config)
            with Session(engine, autoflush=False, expire_on_commit=False) as session:
                yield session
        finally:
            engine.dispose()
            connection.exec_driver_sql(f"DROP DATABASE {name}")
    admin.dispose()


@pytest.fixture
def runner(db_session):
    return sessionmaker(bind=db_session.get_bind(), autoflush=False, expire_on_commit=False)


def submit(client, headers, path, payload, key="one", status=202):
    response = client.post(path, json=payload, headers=headers | {"Idempotency-Key": key})
    assert response.status_code == status, response.text
    return response.json()


def count(db, table):
    return db.scalar(select(func.count()).select_from(table))


def due(db):
    db.execute(update(Job).where(Job.status == "retry").values(available_at=utcnow()))
    db.commit()


def test_competing_claims_replayed_events_and_confirmations(client, runner, db_session):
    headers, _, conn = setup_worker(client)
    payload = {"kind": "message", "connection_id": conn["id"], "text": MESSAGE}
    submit(client, headers, JOBS, payload)
    start = Barrier(4, timeout=30)

    def claim():
        with runner() as db:
            start.wait()
            return ingestion.claim(db)

    with ThreadPoolExecutor(max_workers=4) as pool:
        claims = [pool.submit(claim) for _ in range(4)]
        winner, = [identity for task in claims if (identity := task.result())]
        submit(client, headers, JOBS, payload, "redelivered")
        with runner() as db:
            duplicate = ingestion.claim(db)
        assert duplicate
        start = Barrier(2, timeout=30)

        def process(identity):
            with runner() as db:
                start.wait()
                ingestion.process(db, *identity)

        list(pool.map(process, [winner, duplicate]))
        assert count(db_session, TransactionCandidate) == count(db_session, FinancialEvidence) == 1
        assert count(db_session, Expense) == 0
        candidate = db_session.scalar(select(TransactionCandidate))
        worker_id, candidate_id = candidate.worker_id, candidate.id
        db_session.commit()

        def confirm():
            with runner() as db, ingestion.inbox.mutation(db):
                worker = db.get(Worker, worker_id)
                start.wait()
                ingestion.inbox.review(db, worker, candidate_id, CandidateReview(decision="confirm", version=1))

        tasks = [pool.submit(confirm) for _ in range(2)]
        for task in tasks:
            task.result()
    assert count(db_session, Expense) == 1
    assert str(db_session.scalar(select(func.sum(Expense.amount)))) == "325.50"


@pytest.mark.skipif(not os.getenv("SHIFT_TEST_POSTGRES"), reason="requires independent PostgreSQL row locks")
def test_expired_worker_loses_completion_after_staging(client, runner, db_session, monkeypatch):
    headers, _, conn = setup_worker(client)
    submit(client, headers, f"{CONNECTIONS}/{conn['id']}/sync", {})
    staged, resume = Event(), Event()
    original = ingestion.inbox.ingest

    def pause(db, *args, **kwargs):
        result = original(db, *args, **kwargs)
        db.flush()
        staged.set()
        assert resume.wait(30)
        return result

    monkeypatch.setattr(ingestion.inbox, "ingest", pause)
    with ThreadPoolExecutor(max_workers=1) as pool:
        stale = pool.submit(ingestion.run_one, runner)
        try:
            assert staged.wait(30)
            db_session.execute(update(Job).values(lease_until=utcnow() - timedelta(seconds=1)))
            db_session.commit()
            replacement = ingestion.claim(db_session)
            assert replacement
        finally:
            resume.set()
        assert stale.result()
    assert count(db_session, TransactionCandidate) == count(db_session, FinancialEvidence) == 0
    assert db_session.scalar(select(Job.status)) == "running"
    ingestion.process(db_session, *replacement)
    assert count(db_session, TransactionCandidate) == 1
    assert db_session.scalar(select(Job.status)) == "succeeded"


@pytest.mark.skipif(not os.getenv("SHIFT_TEST_POSTGRES"), reason="requires independent PostgreSQL row locks")
def test_revoke_during_collection(client, runner, db_session, monkeypatch):
    headers, _, conn = setup_worker(client)
    path = f"{CONNECTIONS}/{conn['id']}/sync"
    submit(client, headers, path, {})
    submit(client, headers, path, {}, "next")
    collecting, resume = Event(), Event()
    original = SyntheticConnector.sync

    def pause(*args):
        collecting.set()
        assert resume.wait(30)
        return original(*args)

    monkeypatch.setattr(SyntheticConnector, "sync", pause)
    with ThreadPoolExecutor(max_workers=2) as pool:
        active = pool.submit(ingestion.run_one, runner)
        try:
            assert collecting.wait(30)
            revoke = pool.submit(client.post, f"{API}/consent/{conn['consent_id']}/revoke", headers=headers)
            with runner() as observer:
                deadline = monotonic() + 15
                while True:
                    blocked = observer.connection().exec_driver_sql(
                        "SELECT count(*) FROM pg_stat_activity WHERE datname = current_database() "
                        "AND wait_event_type = 'Lock' AND query LIKE 'UPDATE data_connections%%'"
                    ).scalar()
                    observer.rollback()
                    if blocked:
                        break
                    assert monotonic() < deadline, "revocation did not wait on the connection lock"
                    sleep(0.02)
        finally:
            resume.set()
        assert active.result() and revoke.result().is_success
    assert sorted(db_session.scalars(select(Job.status))) == ["cancelled", "succeeded"]
    pending, = client.get(CANDIDATES, headers=headers).json()
    decide(client, headers, pending, status=409)
    submit(client, headers, path, {}, "revoked", 409)
    assert not ingestion.run_one(runner)
    assert count(db_session, Expense) == 0


def test_retry_cursor_and_permanent_error(client, db_session, runner):
    headers, _, conn = setup_worker(client)
    path = f"{CONNECTIONS}/{conn['id']}"
    transient = {"scenario": "transient"}
    job = submit(client, headers, path + "/sync", transient)
    assert submit(client, headers, path + "/sync", transient) == job
    submit(client, headers, path + "/sync", {}, status=409)
    get = lambda: client.get(JOBS + "/" + job["id"], headers=headers).json()
    assert ingestion.run_one(runner)
    assert get()["status"] == "retry" and not ingestion.run_one(runner)
    assert count(db_session, FinancialEvidence) == 0
    due(db_session)
    assert ingestion.run_one(runner)
    assert get()["status"] == "succeeded" and get()["attempts"] == 2
    assert client.get(path + "/health", headers=headers).json()["has_more"]
    job = submit(client, headers, path + "/sync", {"scenario": "permanent"}, "two")
    ingestion.drain(runner)
    assert get()["status"] == "dead_letter" and get()["error_category"] == "invalid_event"
    assert get()["attempts"] == 1 and "payload" not in get()
    for key in ("three", "four", "five"):
        submit(client, headers, path + "/sync", {}, key)
    ingestion.drain(runner)
    assert not client.get(path + "/health", headers=headers).json()["has_more"]
    assert count(db_session, FinancialEvidence) == count(db_session, TransactionCandidate) == 2


def test_retry_limit_and_no_error_details(client, runner, db_session, monkeypatch):
    headers, _, conn = setup_worker(client)
    def offline(*args):
        raise TransientFailure("sensitive exception data")
    monkeypatch.setattr(SyntheticConnector, "sync", offline)
    submit(client, headers, f"{CONNECTIONS}/{conn['id']}/sync", {})
    for attempt in range(1, 4):
        assert ingestion.run_one(runner)
        job = client.get(JOBS, headers=headers).json()[0]
        assert job["attempts"] == attempt
        assert job["status"] == ("retry" if attempt < 3 else "dead_letter")
        assert "sensitive" not in str(job)
        due(db_session)
    assert not ingestion.run_one(runner)


def test_selection_replay_and_privacy(client, db_session, runner):
    headers, _, conn = setup_worker(client)
    data = {"connection_id": conn["id"], "kind": "message", "text": MESSAGE}
    for text in ("Lunch at 12?", "OTP 123456", MESSAGE + " OTP 123456", "invoice code 9999"):
        submit(client, headers, JOBS, data | {"text": text}, status=422)
    submit(client, headers, JOBS, data | {"text": "x"*2049}, status=413)
    submit(client, headers, JOBS, data | {"text": "x"*350000}, status=413)
    assert count(db_session, Job) == 0
    assert client.post(API + "/extract/document", headers=headers, data={
        "document_type": "receipt", "document_text": "Your OTP is 000000",
    }).status_code == 422
    for key in ("one", "two", "three"):
        submit(client, headers, JOBS, data, key)
    assert "demo-03" not in json.dumps(db_session.scalar(select(Job)).payload)
    ingestion.drain(runner)
    assert count(db_session, FinancialEvidence) == count(db_session, TransactionCandidate) == 1
    assert all(j.payload == {} and j.status == "succeeded" for j in db_session.scalars(select(Job)))
    assert all("demo-03" not in str(row.event_metadata) for row in db_session.scalars(select(AuditEvent)))
    pending = client.get(CANDIDATES, headers=headers).json()[0]
    assert pending["amount"] == "325.50" and pending["category"] == "Fuel"
    assert client.get(API + "/expenses", headers=headers).json() == []
    decide(client, headers, pending)
    assert len(client.get(API + "/expenses", headers=headers).json()) == 1


def test_approved_sms_upload_excludes_raw_fields_and_deduplicates(client, db_session, runner):
    headers, _, conn = setup_worker(client)
    other, _, _ = setup_worker(client, "sms-other")
    selection = {
        "kind": "sms", "connection_id": conn["id"], "fingerprint": "a" * 64,
        "date": "2026-12-13", "amount": "1250.00", "direction": "debit", "economic_type": "transfer",
    }
    for field in ("text", "masked_account", "sender", "reference", "balance", "raw_message"):
        submit(client, headers, JOBS, selection | {field: "fixture-private"}, status=422)
    submit(client, headers, JOBS, selection | {"date": "2026-02-31"}, status=422)
    submit(client, headers, JOBS, selection | {"amount": "0.00"}, status=422)
    submit(client, headers, JOBS, selection | {"economic_type": "expense"}, status=422)
    submit(client, headers, JOBS, selection | {"source_id": conn["id"]}, status=404)
    submit(client, other, JOBS, selection, status=404)
    assert count(db_session, Job) == 0
    submit(client, headers, JOBS, selection)
    submit(client, headers, JOBS, selection, "retry")
    ingestion.drain(runner)
    assert count(db_session, FinancialEvidence) == count(db_session, TransactionCandidate) == 1
    evidence = db_session.scalar(select(FinancialEvidence))
    assert evidence.parser_version == "sms-v1"
    assert evidence.sanitized_fields == {"economic_type": "transfer", "direction": "debit"}
    pending = client.get(CANDIDATES, headers=headers).json()[0]
    assert pending["occurred_at"] == "2026-12-12T18:30:00Z"
    assert pending["amount"] == "1250.00"
    decide(client, headers, pending)
    assert client.get(API + "/expenses", headers=headers).json() == []
    assert client.post(f"{CONNECTIONS}/{conn['id']}/revoke", headers=headers).is_success
    submit(client, headers, JOBS, selection, "after-revoke", 409)


@pytest.mark.parametrize("consent", [True, False])
def test_revoke_fences_leased_and_queued_work(client, runner, db_session, consent):
    headers, _, conn = setup_worker(client)
    other, _, _ = setup_worker(client, "other-worker")
    path = f"{CONNECTIONS}/{conn['id']}"
    first = submit(client, headers, path + "/sync", {})
    assert client.get(f"{JOBS}/{first['id']}", headers=other).status_code == 404
    submit(client, other, path + "/sync", {}, status=404)
    with runner() as db:
        claim = ingestion.claim(db)
    submit(client, headers, JOBS, {"connection_id": conn["id"], "kind": "message", "text": MESSAGE}, "next")
    target = f"{API}/consent/{conn['consent_id']}" if consent else path
    assert client.post(target + "/revoke", headers=headers).is_success
    with runner() as db:
        ingestion.process(db, *claim)
    assert not ingestion.run_one(runner)
    assert client.get(path + "/health", headers=headers).json()["status"] == "revoked"
    assert all(j.status == "cancelled" and not j.payload for j in db_session.scalars(select(Job)))
    assert count(db_session, FinancialEvidence) == 0
    submit(client, headers, path + "/sync", {}, status=409)


def test_expired_lease_recovers_after_restart(client, runner, db_session):
    headers, _, conn = setup_worker(client)
    submit(client, headers, f"{CONNECTIONS}/{conn['id']}/sync", {})
    with runner() as db:
        stale = ingestion.claim(db)
    with runner() as db:
        assert ingestion.claim(db) is None
        db.execute(update(Job).values(lease_until=utcnow() - timedelta(seconds=1)))
        db.commit()
        new = ingestion.claim(db)
        assert stale != new
    with runner() as db:
        ingestion.process(db, *stale)
        assert count(db, FinancialEvidence) == 0
        ingestion.process(db, *new)
    assert count(db_session, FinancialEvidence) == 1


def test_partial_page_rolls_back_before_redelivery(client, runner, db_session, monkeypatch):
    headers, source, conn = setup_worker(client)
    batch = {
        "connection_id": conn["id"], "kind": "csv", "source_id": source["id"],
        "csv_content": "date,gross,reference_id\n2026-12-13,200,A1\n2026-12-13,200,A2",
    }
    submit(client, headers, JOBS, batch)
    original = ingestion.inbox.ingest

    def fail_after_first(db, worker, payload, key):
        if payload.reference == "A2":
            raise TransientFailure()
        return original(db, worker, payload, key)

    monkeypatch.setattr(ingestion.inbox, "ingest", fail_after_first)
    assert ingestion.run_one(runner)
    assert count(db_session, FinancialEvidence) == count(db_session, TransactionCandidate) == 0
    monkeypatch.setattr(ingestion.inbox, "ingest", original)
    due(db_session)
    assert ingestion.run_one(runner)
    submit(client, headers, JOBS, batch, "again")
    assert ingestion.run_one(runner)
    assert count(db_session, FinancialEvidence) == count(db_session, TransactionCandidate) == 2
    assert client.get(API + "/earnings", headers=headers).json() == []


def test_crash_budget_eventually_dead_letters(client, runner, db_session):
    headers, _, conn = setup_worker(client)
    submit(client, headers, f"{CONNECTIONS}/{conn['id']}/sync", {})
    for _ in range(3):
        with runner() as db:
            assert ingestion.claim(db)
            db.execute(update(Job).values(lease_until=utcnow() - timedelta(seconds=1)))
            db.commit()
    ingestion.drain(runner)
    job = db_session.scalar(select(Job))
    assert job.attempts == 3 and job.status == "dead_letter"
    assert job.error_category == "lease_expired" and not job.payload


def test_generated_csv_digest_can_contain_long_digit_runs(client, monkeypatch):
    headers, source, conn = setup_worker(client)
    digest = "csv_0123456789abcdef12345678"
    monkeypatch.setattr("app.services.csv_import._build_fingerprint", lambda **kwargs: digest)
    payload = {
        "connection_id": conn["id"], "source_id": source["id"], "kind": "csv",
        "csv_content": "date,gross,reference_id\n2026-12-11,800,",
    }
    submit(client, headers, JOBS, payload)
    supplied = payload | {"csv_content": payload["csv_content"] + "csv_9876543210abcdef12345678"}
    submit(client, headers, JOBS, supplied, "supplied", 422)


def test_csv_preview_commit_and_document_preview(client, runner, db_session):
    headers, source, conn = setup_worker(client)
    csv = {"source_id": source["id"], "csv_content":
           "date,gross,tip,bonus,deduction_amount,payout_at,notes\n2026-12-11,800,1,2,4,2026-12-15,private note"}
    assert client.post(API + "/earnings/import/preview", headers=headers, json=csv).json()["ready_count"] == 1
    submit(client, headers, API + "/earnings/import/commit", csv | {"connection_id": conn["id"]})
    assert "private note" not in json.dumps(db_session.scalar(select(Job)).payload)
    doc = client.post(API + "/extract/document", headers=headers, data={
        "document_type": "receipt", "document_text": "Fuel total INR 280.00 2026-12-12",
    }).json()
    entry = doc["proposed_expenses"][0]
    for key in ("doc", "doc-retry"):
        submit(client, headers, JOBS, {
            "kind": "document", "document_id": doc["document_id"], "amount": entry["amount"],
            "category": entry["category"], "occurred_at": entry["spent_at"],
            "expense_type": entry["expense_type"], "connection_id": conn["id"],
        }, key)
    ingestion.drain(runner)
    rows = client.get(CANDIDATES + "?connection_id=" + conn["id"], headers=headers).json()
    assert len(rows) == 2
    assert not client.get(API + "/earnings", headers=headers).json()
    for row in rows:
        decide(client, headers, row)
    earning = client.get(API + "/earnings", headers=headers).json()[0]
    assert [earning[k] for k in ("gross_amount", "tip_amount", "incentive_amount", "deduction_amount")] == [
        "800.00", "1.00", "2.00", "4.00"]
    assert earning["payout_at"].startswith("2026-12-15")
    assert client.get(API + "/expenses", headers=headers).json()[0]["amount"] == "280.00"
