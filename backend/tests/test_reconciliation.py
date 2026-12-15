"""Phase 09 end-to-end controls. Also run on isolated PostgreSQL via test_ingestion."""
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.models.ledger import CanonicalTransaction, ReconciliationChange
from app.models.tables import Worker
from app.schemas.ledger import CandidateReview
from app.schemas.reconciliation import Allocate
from app.services import inbox, ingestion, reconciliation
from test_ingestion import JOBS, db_session, runner, submit
from test_ledger_contracts import API, CANDIDATES, SUMMARY, TRANSACTIONS, decide, ingest, observation, setup_worker

QUEUE = API + "/reconciliation/conflicts"
RESOLVE = API + "/reconciliation/resolve"


def get(client, headers):
    response = client.get(QUEUE, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def resolve(client, headers, action, *, status=200, key=None, revision=None, **fields):
    if revision is None:
        revision = get(client, headers)["revision"]
    response = client.post(RESOLVE, headers=headers | {"Idempotency-Key": key or uuid4().hex},
                           json=dict(action=action, revision=revision, **fields))
    assert response.status_code == status, response.text
    return response.json()


def credit(client, account, ref="NEFT-850", **fields):
    headers, source, connection = account
    key = uuid4().hex
    body = observation(source, connection, source_id=None, economic_type="payout_receipt",
                       reference=ref, external_id=key) | fields
    return ingest(client, headers, body, key)


def post(client, account, **fields):
    return decide(client, account[0], credit(client, account, **fields))["transaction_id"]


def test_three_concurrent_credits_one_post_independent_equal_payments(client, runner, db_session):
    account = headers, source, _ = setup_worker(client)
    before = client.get(SUMMARY, headers=headers).json()
    notifications = [credit(client, account, ref=ref) for ref in ("UTR-0850", "utr-0850", "UTR-0850")]
    gate = Barrier(3, timeout=25)

    def confirm(candidate):
        with runner() as session, inbox.mutation(session):
            worker = session.get(Worker, UUID(source["worker_id"]))
            gate.wait()
            return inbox.review(session, worker, UUID(candidate["id"]),
                                CandidateReview(decision="confirm", version=1)).transaction_id

    with ThreadPoolExecutor(max_workers=3) as pool:
        ids = list(pool.map(confirm, notifications))
    assert len(set(ids)) == 1
    for notification in notifications:
        assert decide(client, headers, notification)["transaction_id"] == str(ids[0])
    events = client.get(TRANSACTIONS, headers=headers).json()
    assert len(events) == 1 and events[0]["amount"] == "850.00"
    assert events[0]["verification_status"] == "imported" and events[0]["projection"] is None
    assert len(client.get(f"{TRANSACTIONS}/{ids[0]}/evidence", headers=headers).json()) == 3
    assert post(client, account, ref="UTR-0851") != str(ids[0])
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 2
    assert client.get(SUMMARY, headers=headers).json() == before
    assert [change.action for change in db_session.scalars(select(ReconciliationChange).order_by(
        ReconciliationChange.revision))] == ["confirm", "exact", "exact", "confirm"]


def test_real_sms_message_and_statement_manual_match_and_retry(client, runner):
    from test_bank_statements import consent, queue, upload
    headers, _, connection = setup_worker(client)
    bank = consent(client, headers)["connection"]["id"]
    queue(client, headers, bank, upload("12/12/2026,,QuickBite delivery payout,TF900,,850.00,,"))
    ingestion.drain(runner)
    row, = client.get(CANDIDATES, headers=headers).json()
    target = decide(client, headers, row)["transaction_id"]
    submit(client, headers, JOBS, {"kind": "message", "connection_id": connection["id"],
                                  "text": "Payout received INR 850 on 2026-12-12 ref TF900"})
    submit(client, headers, JOBS, {"kind": "sms", "connection_id": connection["id"],
        "economic_type": "payout_receipt", "direction": "credit", "amount": "850.00",
        "date": "2026-12-12", "fingerprint": "d" * 64}, "sms")
    ingestion.drain(runner)
    pending = client.get(CANDIDATES + "?review_state=pending", headers=headers).json()
    assert len(pending) == 2
    for candidate in pending:
        decide(client, headers, candidate, status=409)
        view = get(client, headers)
        match = view["conflicts"][0]["matches"][0]
        assert match["method"] == "review" and "same_local_day" in match["reasons"]
        decision = dict(candidate_id=candidate["id"], transaction_id=target, revision=view["revision"],
                        key="link-" + candidate["id"])
        first = resolve(client, headers, "link", **decision)
        assert first == resolve(client, headers, "link", **decision)
        resolve(client, headers, "link", **(decision | {"key": "stale"}), status=409)
        resolve(client, headers, "link", **(decision | {"transaction_id": str(uuid4())}), status=409)
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 1
    assert len(client.get(f"{TRANSACTIONS}/{target}/evidence", headers=headers).json()) == 3
    assert not get(client, headers)["conflicts"]


def test_collisions_and_worker_isolation(client):
    account = headers, _, _ = setup_worker(client)
    second = setup_worker(client, "worker-two")
    target = post(client, account)
    post(client, second)
    post(client, account, masked_account="****9999")
    conflicting = credit(client, account, amount="850.01")
    decide(client, headers, conflicting, status=409)
    review, = get(client, headers)["conflicts"]
    match, = review["matches"]
    assert match["method"] == "collision" and not match["linkable"]
    assert "amount_conflict" in match["reasons"]
    resolve(client, headers, "link", candidate_id=conflicting["id"], transaction_id=target, status=409)
    resolve(client, second[0], "separate", candidate_id=conflicting["id"], status=404)
    resolve(client, headers, "separate", candidate_id=conflicting["id"])
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 3
    assert len(get(client, second[0])["groups"]) == 1
    for kind in ("refund", "reversal", "transfer"):
        post(client, account, economic_type=kind)
    assert not client.get(API + "/earnings", headers=headers).json()
    assert not client.get(API + "/expenses", headers=headers).json()
    assert len([e for e in client.get(TRANSACTIONS, headers=headers).json() if e["received_at"]]) == 3


def test_split_after_first_link_to_preexisting_candidate(client, runner):
    from app.models.ledger import TransactionCandidate
    account = headers, source, _ = setup_worker(client)
    existing = credit(client, account)
    # Simulate a confirmed Phase 08 event with a candidate and no reconciliation history.
    with runner() as db, inbox.mutation(db):
        worker = db.get(Worker, UUID(source["worker_id"]))
        row = db.get(TransactionCandidate, UUID(existing["id"]))
        tx = inbox.post_candidate(db, worker, row)
        row.transaction_id, row.version, row.review_state = tx, 2, "confirmed"
    incoming = credit(client, account, ref=None)
    resolve(client, headers, "link", transaction_id=str(tx), candidate_id=incoming["id"])
    resolve(client, headers, "split", candidate_id=incoming["id"])
    resolve(client, headers, "split", candidate_id=existing["id"], status=409)
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 2


def test_ambiguous_review_split_relink_and_merge(client):
    account = headers, _, _ = setup_worker(client)
    a = post(client, account, ref="FIRST")
    b = post(client, account, ref="SECOND")
    candidate = credit(client, account, ref=None)
    cid = candidate["id"]
    decide(client, headers, candidate, status=409)
    assert len(get(client, headers)["conflicts"][0]["matches"]) == 2
    resolve(client, headers, "link", transaction_id=a, candidate_id=cid)
    resolve(client, headers, "relink", transaction_id=b, candidate_id=cid)
    assert len(client.get(f"{TRANSACTIONS}/{b}/evidence", headers=headers).json()) == 2
    split = resolve(client, headers, "split", candidate_id=cid)
    assert split["transaction_id"] not in (a, b)
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 3
    resolve(client, headers, "merge", transaction_id=a, candidate_id=cid)
    assert len(client.get(TRANSACTIONS, headers=headers).json()) == 2
    assert len(client.get(f"{TRANSACTIONS}/{a}/evidence", headers=headers).json()) == 2
    assert len(client.get(TRANSACTIONS + "?status=voided", headers=headers).json()) == 1


def test_expense_projection_and_reversible_classification(client):
    account = headers, _, _ = setup_worker(client)
    before = client.get(SUMMARY, headers=headers).json()
    fields = dict(direction="debit", economic_type="expense", category="Fuel", expense_type="work_related")
    one = post(client, account, **fields)
    second = credit(client, account, **fields)
    assert decide(client, headers, second)["transaction_id"] == one
    path = API + "/expenses"
    assert len(client.get(path, headers=headers).json()) == 1
    cid = second["id"]
    resolve(client, headers, "split", candidate_id=cid)
    assert len(client.get(path, headers=headers).json()) == 2
    resolve(client, headers, "merge", candidate_id=cid, transaction_id=one)
    assert len(client.get(path, headers=headers).json()) == 1
    resolve(client, headers, "split", candidate_id=cid)
    resolve(client, headers, "correct", candidate_id=cid, classification="internal_transfer")
    assert len(client.get(path, headers=headers).json()) == 1
    resolve(client, headers, "correct", candidate_id=cid, classification="original")
    assert len(client.get(path, headers=headers).json()) == 2
    assert client.get(SUMMARY, headers=headers).json() != before


def test_allocation_many_to_many_paise_overflow_and_release(client, runner):
    account = headers, source, connection = setup_worker(client)
    submit(client, headers, JOBS, {"kind": "csv", "source_id": source["id"], "connection_id": connection["id"],
        "csv_content": "date,gross,tip,deduction,reference_id\n2026-12-10,800,0.01,50,E1\n2026-12-11,200,0,0,E2"})
    ingestion.drain(runner)
    e2, e1 = [decide(client, headers, row)["transaction_id"]
              for row in client.get(CANDIDATES, headers=headers).json()]
    first = post(client, account, ref="P1", amount="600.00")
    second = post(client, account, ref="P2", amount="350.01")
    before = client.get(SUMMARY, headers=headers).json()

    def allocate(e, r, amount, status=200):
        return resolve(client, headers, "allocate", earning_id=e, receipt_id=r, amount=amount, status=status)

    allocate(e1, first, "600.00")
    allocate(e1, second, "150.02", 409)
    allocate(e1, second, "150.01")
    allocate(e2, first, "0.01", 409)
    allocate(e2, second, "200.00")
    allocate(e2, second, "200.001", 422)
    allocate(e2, second, 100, 422)
    allocate(e2, post(client, account, economic_type="refund"), "1.00", 409)
    view = get(client, headers)
    assert len(view["allocations"]) == 3
    assert sum(Decimal(a["amount"]) for a in view["allocations"]) == Decimal("950.01")
    assert client.get(SUMMARY, headers=headers).json() == before
    earning = next(tx for tx in client.get(TRANSACTIONS, headers=headers).json() if tx["id"] == e1)
    deletion = API + "/earnings/" + earning["projection"]["earning_id"]
    assert client.delete(deletion, headers=headers).status_code == 409
    allocate(e1, first, "0.00")
    allocate(e1, second, "0.00")
    assert client.delete(deletion, headers=headers).status_code == 204
    assert len(get(client, headers)["allocations"]) == 1


def test_simultaneous_allocations_cannot_overdraw(client, runner):
    account = headers, source, connection = setup_worker(client)
    earning = decide(client, headers, ingest(client, headers, observation(source, connection)))["transaction_id"]
    receipts = [post(client, account, ref=f"P{i}", amount="600.00") for i in range(2)]
    start = Barrier(2, timeout=25)
    revision = get(client, headers)["revision"]

    def run(receipt):
        with runner() as db:
            worker = db.get(Worker, UUID(source["worker_id"]))
            start.wait()
            try:
                with inbox.mutation(db):
                    reconciliation.resolve(db, worker, Allocate(
                        action="allocate", earning_id=earning, receipt_id=receipt,
                        amount="600.00", revision=revision,
                    ), receipt, False)
            except HTTPException as exc:
                return exc.status_code
            return 200

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run, receipts)) == [200, 409]
    assert len(get(client, headers)["allocations"]) == 1


def test_csv_fingerprint_across_reference_formats_and_revoke(client, runner):
    headers, source, conn = setup_worker(client)
    base = {"source_id": source["id"], "csv_content": "date,gross\n2026-12-10,55.55"}
    commit = API + "/earnings/import/commit"
    assert client.post(commit, headers=headers, json=base).json()["imported_count"] == 1
    changed = base | {"csv_content": "date,gross,reference_id\n2026-12-10,55.55,REFERENCE"}
    preview = client.post(API + "/earnings/import/preview", headers=headers, json=changed).json()
    assert preview["review_count"] == 1 and preview["ready_count"] == 0
    assert client.post(commit, headers=headers, json=changed).status_code == 422
    submit(client, headers, JOBS, dict(changed, kind="csv", connection_id=conn["id"]))
    ingestion.drain(runner)
    view = get(client, headers)
    row, = view["conflicts"]
    match, = row["matches"]
    assert "same_earning_fingerprint" in match["reasons"]
    resolve(client, headers, "link", candidate_id=row["candidate_id"], transaction_id=match["transaction_id"])
    assert len(client.get(API + "/earnings", headers=headers).json()) == 1
    assert client.post(f"{API}/connections/{conn['id']}/revoke", headers=headers).is_success
    resolve(client, headers, "split", candidate_id=row["candidate_id"], status=409)
    assert len(client.get(API + "/earnings", headers=headers).json()) == 1
