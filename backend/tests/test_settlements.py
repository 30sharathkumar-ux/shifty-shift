"""Worker reviewed estimates, receipt/reversal links and complaint draft lifecycle."""

from concurrent.futures import ThreadPoolExecutor
from datetime import date
from threading import Barrier
from uuid import UUID, uuid4

from fastapi import HTTPException

from app.models.ledger import PlatformSettlement
from app.models.tables import Worker
from app.schemas.settlements import Payment
from app.services import inbox, ingestion, reconciliation, settlements
from test_ingestion import JOBS, db_session, runner, submit
from test_ledger_contracts import API, CANDIDATES, SUMMARY, decide, ingest, observation, setup_worker

ROOT = API + "/settlements"
GRIEVANCES = API + "/trust/grievances"


def post(client, headers, path, payload, status=200, key=None):
    response = client.post(path, headers=headers | {"Idempotency-Key": key or uuid4().hex}, json=payload)
    assert response.status_code == status, response.text
    return response.json()


def get(client, headers, path):
    response = client.get(path, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def event(client, account, **fields):
    headers, source, connection = account
    external_id = uuid4().hex
    candidate = ingest(client, headers, observation(source, connection, external_id=external_id,
        reference=external_id) | fields, external_id)
    return decide(client, headers, candidate)["transaction_id"]


def track(client, account, earning, due="2026-12-15", amount="3200.00"):
    return post(client, account[0], ROOT, {"earning_id": earning, "expected_amount": amount, "due_date": due},
                status=201)


def payment(client, account, row, tx, amount, action="receipt", status=200, key=None):
    return post(client, account[0], ROOT + "/" + row["id"] + "/update", dict(
        action=action, transaction_id=tx, amount=amount, version=row["version"],
    ), status=status, key=key)


def test_exact_difference_due_date_partial_and_reviewed_correction(client, monkeypatch):
    account = headers, _, _ = setup_worker(client)
    earning = event(client, account, amount="3200.00")
    a = event(client, account, source_id=None, amount="2800.00", economic_type="payout_receipt")
    b = event(client, account, source_id=None, amount="300.00", economic_type="payout_receipt")
    before = get(client, headers, SUMMARY)
    monkeypatch.setattr(settlements, "today", lambda: date(2026, 12, 15))
    row = track(client, account, earning)
    assert row["status"] == "pending" and row["days_past_due"] == 0
    stock = payment(client, account, row, a, "2800.00", key="initial-receipt")
    assert stock == payment(client, account, row, a, "2800.00", key="initial-receipt")
    assert stock["status"] == "partially_received" and stock["difference"] == "400.00"
    assert stock["components"] == []
    url = ROOT + "/" + stock["id"]
    monkeypatch.setattr(settlements, "today", lambda: date(2026, 12, 16))
    late = get(client, headers, url)
    assert late["status"] == "overdue" and late["days_past_due"] == 1
    updated = payment(client, account, late, b, "300.00")
    assert updated["net_received"] == "3100.00" and updated["difference"] == "100.00"
    corrected = post(client, headers, url + "/update", dict(action="adjust", version=updated["version"],
        due_date="2026-12-15", expected_amount="3100.00", reason="platform_update"))
    assert corrected["status"] == "adjusted" and corrected["difference"] == "0.00"
    assert corrected["original_expected"] == "3200.00" and len(corrected["receipts"]) == 2
    assert corrected["history"][-1]["action"] == "adjusted"
    assert get(client, headers, SUMMARY) == before


def test_saved_complaint_is_previewed_scoped_and_persistent(client, monkeypatch):
    account = headers, _, _ = setup_worker(client)
    other, _, _ = setup_worker(client, "settlements-other")
    earning = event(client, account, amount="3200.00")
    receipt = event(client, account, source_id=None, amount="2800.00", economic_type="payout_receipt")
    monkeypatch.setattr(settlements, "today", lambda: date(2026, 12, 16))
    row = payment(client, account, track(client, account, earning), receipt, "2800.00")
    url = ROOT + "/" + row["id"]
    assert client.get(url, headers=other).status_code == 404
    assert client.get(url + "/dispute", headers=other).status_code == 404
    draft = get(client, headers, url + "/dispute")
    assert "400.00" in draft["description"] and "1 calendar day" in draft["description"]
    assert draft["receipt_ids"] == [receipt] and draft["earning_id"] == earning
    assert "official worker app" in draft["next_authorized_contact"]
    body = {"snapshot": draft["snapshot"], "confirmed": True}
    post(client, headers, url + "/dispute", body | {"confirmed": False}, status=422)
    assert get(client, headers, GRIEVANCES) == []
    current = payment(client, account, row, receipt, "2700.00")
    post(client, headers, url + "/dispute", body, status=409)
    draft = get(client, headers, url + "/dispute")
    body["snapshot"] = draft["snapshot"]
    saved = post(client, headers, url + "/dispute", body, status=201, key="confirmed-draft")
    assert saved == post(client, headers, url + "/dispute", body, status=201, key="confirmed-draft")
    assert saved["status"] == "saved_draft" and saved["settlement_id"] == current["id"]
    assert saved["settlement_evidence"] == {
        "earning_id": earning, "receipt_ids": [receipt], "reversal_ids": [],
    }
    assert get(client, headers, GRIEVANCES) == [saved]
    assert get(client, other, GRIEVANCES) == []
    assert get(client, headers, url)["status"] == "disputed"
    post(client, headers, f"{GRIEVANCES}/{saved['ticket_id']}/resolve", {})
    assert get(client, headers, url)["status"] == "overdue"


def test_reversal_links_stop_overuse_and_preserve_locked_receipts(client):
    account = headers, _, _ = setup_worker(client)
    earning = event(client, account, amount="3200.00")
    receipt = event(client, account, source_id=None, economic_type="payout_receipt", amount="3200.00")
    reversal = event(client, account, source_id=None, economic_type="reversal", direction="debit", amount="3200.00")
    row = payment(client, account, track(client, account, earning), receipt, "3200.00")
    assert row["status"] == "matched"
    reversed_row = payment(client, account, row, reversal, "3200.00", action="reversal")
    assert reversed_row["status"] == "reversed" and reversed_row["net_received"] == "0.00"
    payment(client, account, reversed_row, receipt, "0.00", status=409)
    earning2 = event(client, account, amount="3200.00")
    second = track(client, account, earning2)
    payment(client, account, second, receipt, "0.01", status=409)
    receipt2 = event(client, account, source_id=None, economic_type="payout_receipt", amount="3200.00")
    second = payment(client, account, second, receipt2, "3200.00")
    payment(client, account, second, reversal, "0.01", action="reversal", status=409)
    recovered = payment(client, account, reversed_row, reversal, "0.00", action="reversal")
    assert recovered["status"] == "matched" and recovered["reversals"] == []


def test_concurrent_reversal_shares_cannot_exceed_bank_debit(client, runner):
    account = headers, source, _ = setup_worker(client)
    settlements_to_race = []
    for _ in range(2):
        earning = event(client, account, amount="600.00")
        receipt = event(client, account, source_id=None, economic_type="payout_receipt", amount="600.00")
        settlements_to_race.append(payment(client, account, track(client, account, earning, amount="600.00"),
                                          receipt, "600.00"))
    reversal = event(client, account, source_id=None, economic_type="reversal", direction="debit", amount="600.00")
    gate = Barrier(2, timeout=25)

    def run(item):
        with runner() as db:
            worker = db.get(Worker, UUID(source["worker_id"]))
            gate.wait()
            try:
                with inbox.mutation(db):
                    reconciliation.serialize(db, worker.id)
                    row = inbox.owned(db, worker, PlatformSettlement, UUID(item["id"]))
                    settlements.apply_update(db, worker, row, Payment(
                        action="reversal", transaction_id=reversal, amount="600.00", version=item["version"],
                    ), False)
            except HTTPException as exc:
                return exc.status_code
        return 200

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(run, settlements_to_race)) == [200, 409]
    rows = get(client, headers, ROOT)
    assert {item["status"] for item in rows} == {"matched", "reversed"}


def test_statement_comparison_requires_two_retained_documents(client, runner):
    account = headers, source, connection = setup_worker(client)

    def document(ref, expected, *, incentive="300.00", deduction="200.00"):
        submit(client, headers, JOBS, {
            "kind": "document", "connection_id": connection["id"], "source_id": source["id"],
            "document_id": ref * 64, "amount": "3100.00", "incentive_amount": incentive,
            "tip_amount": "0.00", "deduction_amount": deduction, "occurred_at": "2026-12-13T00:00:00+05:30",
            "settlement": {"bonus_amount": "0.00", "expected_payout": expected,
                           "expected_payout_at": "2026-12-15T00:00:00+05:30"},
        }, ref)
        ingestion.drain(runner)
        row, = get(client, headers, CANDIDATES + "?review_state=pending")
        return row

    original = document("a", "3200.00")
    earning = decide(client, headers, original)["transaction_id"]
    option, = get(client, headers, ROOT + "/options")
    assert option["due_date"] == "2026-12-15" and option["based_on_statement"]
    row = track(client, account, earning)
    assert row["expected_candidate_id"] == original["id"] and row["components"] == []
    revision = document("b", "3100.00", incentive="250.00", deduction="250.00")
    url = ROOT + "/" + row["id"]
    proposed, = get(client, headers, url + "/statement-options")
    assert proposed["candidate_id"] == revision["id"]
    updated = post(client, headers, url + "/update", dict(action="adjust", version=row["version"],
        expected_amount="3100.00", due_date="2026-12-15", reason="platform_update",
        statement_candidate_id=revision["id"]))
    assert [item["difference"] for item in updated["components"]] == ["50.00", "-50.00"]
    assert get(client, headers, CANDIDATES + "?review_state=pending") == []
    response = client.delete(API + "/inbox/evidence/" + revision["evidence_id"], headers=headers)
    assert response.status_code == 204
    assert get(client, headers, url)["components"] == []
