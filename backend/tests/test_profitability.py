"""Historical session coverage, exact attribution, and paired observations."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from threading import Barrier
from uuid import UUID, uuid4

from fastapi import HTTPException
import pytest

from app.models.tables import Worker
from app.schemas.profitability import SessionInput
from app.services import inbox, profitability, reconciliation
from test_ingestion import db_session, runner
from test_ledger_contracts import API, SUMMARY, TRANSACTIONS, decide, ingest, observation, setup_worker

SESSIONS = API + "/work-sessions"
REPORT = API + "/profitability"
PERIOD = {"start_date": "2026-12-01", "end_date": "2026-12-10"}


@pytest.fixture(autouse=True)
def fixed_today(monkeypatch):
    monkeypatch.setattr(profitability, "utcnow", lambda: datetime(2026, 12, 14, 12, tzinfo=timezone.utc))


def write(client, headers, path, body, status=201, key=None):
    response = client.post(path, headers=headers | {"Idempotency-Key": key or uuid4().hex}, json=body)
    assert response.status_code == status, response.text
    return response.json()


def platform(client, headers, name):
    result = client.post(API + "/sources", headers=headers, json={"source_name": name, "work_category": "delivery"})
    assert result.status_code in (200, 201), result.text
    return result.json()


def ledger_entry(client, headers, kind, day, amount, **fields):
    when = day + "T06:00:00+05:30"
    if kind == "earnings":
        body = {"gross_amount": amount, "earned_at": when} | fields
    else:
        body = {"amount": amount, "spent_at": when, "expense_type": "work_related", "category": "Fixture fuel"} | fields
    response = client.post(API + "/" + kind, headers=headers, json=body)
    assert response.status_code == 201, response.text
    projection = "earning_id" if kind == "earnings" else "expense_id"
    original_id = response.json()["id"]
    return next(row["id"] for row in client.get(TRANSACTIONS, headers=headers).json()
                if row["projection"] and row["projection"].get(projection) == original_id)


def payload(source, day="2026-12-01", start="06:00", end="08:00", **values):
    return {
        "source_id": source["id"], "work_date": day,
        "started_at": day + "T" + start + ":00+05:30" if start else None,
        "ended_at": day + "T" + end + ":00+05:30" if end else None,
        "distance_km": "10.000", "incentive_context": "standard", "costs_reviewed": True,
        "confirmed": True,
    } | values


def report(client, headers, **filters):
    response = client.get(REPORT, headers=headers, params=PERIOD | filters)
    assert response.status_code == 200, response.text
    return response.json()


def test_unknown_zero_denominators_and_voided_inputs(client):
    headers, source, _ = setup_worker(client)
    earned = ledger_entry(client, headers, "earnings", "2026-12-01", "220.01", source_id=source["id"])
    data = payload(source, start=None, end=None, distance_km="0", earning_ids=[earned])
    write(client, headers, SESSIONS, data | {"confirmed": False}, status=422)
    write(client, headers, SESSIONS, payload(source, start="06:00", end="06:00"), status=422)
    row = write(client, headers, SESSIONS, data, key="unknown-hours")
    assert row == write(client, headers, SESSIONS, data, key="unknown-hours")
    activity = report(client, headers)["platforms"][0]["activity"]
    assert activity["net_after_assigned_costs"] == "220.01"
    assert activity["net_per_hour"] is None and activity["net_per_km"] is None
    assert activity["sessions_with_hours"] == 0 and activity["sessions_with_distance"] == 1
    body = payload(source, distance_km="3.125", earning_ids=[earned], version=row["version"])
    corrected = write(client, headers, SESSIONS + "/" + row["id"] + "/correct", body, status=200)
    write(client, headers, SESSIONS + "/" + row["id"] + "/correct", body, status=409)
    activity = report(client, headers)["platforms"][0]["activity"]
    assert activity["net_per_hour"] == "110.01" and activity["net_per_km"] == "70.40"

    tx = next(item for item in client.get(TRANSACTIONS, headers=headers).json() if item["id"] == earned)
    assert client.delete(API + "/earnings/" + tx["projection"]["earning_id"], headers=headers).status_code == 204
    activity = report(client, headers)["platforms"][0]["activity"]
    assert activity["net_per_hour"] is None and activity["net_after_assigned_costs"] is None
    assert activity["sessions_with_reviewed_costs"] == 0
    gone = write(client, headers, SESSIONS + "/" + row["id"] + "/void", {
        "version": corrected["version"], "confirmed": True,
    }, status=200)
    assert gone["voided_at"] and gone["entries"] == []


def test_matched_dates_same_bands_and_incentive_conditions(client):
    headers, a, _ = setup_worker(client)
    b = platform(client, headers, "Second fictional platform")
    compare = {"source_id": a["id"], "compare_source_id": b["id"]}
    recorded = {}
    for day, a_amount, a_cost, b_amount in (
        ("2026-12-01", "220.01", "20.01", "100.00"),
        ("2026-12-02", "250.00", "40.00", "150.00"),
    ):
        ea = ledger_entry(client, headers, "earnings", day, a_amount, source_id=a["id"], deduction_amount="10.00")
        eb = ledger_entry(client, headers, "earnings", day, b_amount, source_id=b["id"])
        work = ledger_entry(client, headers, "expenses", day, a_cost)
        context = "standard" if day.endswith("01") else "target_based"
        write(client, headers, SESSIONS, payload(a, day, earning_ids=[ea], expense_ids=[work]))
        data = payload(b, day, start="09:00", end="10:00", incentive_context=context, earning_ids=[eb])
        recorded[day] = write(client, headers, SESSIONS, data), data
    ledger_entry(client, headers, "expenses", "2026-12-02", "37.17")
    ledger_entry(client, headers, "expenses", "2026-12-02", "300.00", expense_type="household")

    initial = report(client, headers, **compare)
    assert initial["comparison"]["sample"] == "insufficient"
    assert initial["comparison"]["matched_dates"] == 1
    assert all(item["activity"]["net_per_hour"] is None for item in initial["comparison"]["platforms"])
    assert initial["unallocated_operating_costs"] == "37.17"
    # An explicitly timed session cannot overlap on any source.
    write(client, headers, SESSIONS, payload(b, start="07:00", end="09:00"), status=409)
    second, data = recorded["2026-12-02"]
    url = SESSIONS + "/" + second["id"] + "/correct"
    late = write(client, headers, url, data | {
        "incentive_context": "standard", "version": second["version"],
        "started_at": "2026-12-02T13:00:00+05:30", "ended_at": "2026-12-02T14:00:00+05:30",
    }, status=200)
    assert report(client, headers, **compare)["comparison"]["matched_dates"] == 1
    write(client, headers, url, data | {"incentive_context": "standard", "version": late["version"]}, status=200)
    result = report(client, headers, **compare)["comparison"]
    assert result["sample"] == "matched_observations" and result["matched_dates"] == 2
    assert [window["time_band"] for window in result["windows"]] == ["06:00–12:00"] * 2
    first, second = result["platforms"]
    assert (first["source_id"], second["source_id"]) == (a["id"], b["id"])
    assert first["activity"]["net_per_hour"] == "97.50"
    assert second["activity"]["net_per_hour"] == "125.00"
    assert first["activity"]["minimum_session_net_per_hour"] == "95.00"
    assert first["activity"]["maximum_session_net_per_hour"] == "100.00"


def test_assignment_scope_shared_cost_concurrency_and_release(client, runner):
    headers, a, _ = setup_worker(client)
    b = platform(client, headers, "Second gig")
    other, other_source, _ = setup_worker(client, "other-worker")
    shared_cost = ledger_entry(client, headers, "expenses", "2026-12-01", "35.11")
    pre = client.get(SUMMARY, headers=headers).json()
    invalid = payload(other_source, expense_ids=[shared_cost])
    write(client, other, SESSIONS, invalid, status=409)
    gate = Barrier(2, timeout=25)

    def assign(source):
        data = SessionInput.model_validate(payload(source, start=None, end=None, expense_ids=[shared_cost]))
        with runner() as db:
            worker = db.get(Worker, UUID(a["worker_id"]))
            gate.wait()
            try:
                with inbox.mutation(db):
                    reconciliation.serialize(db, worker.id)
                    return profitability.replace(db, worker, data).id
            except HTTPException as exc:
                return exc.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(assign, [a, b]))
    assert sum(value == 409 for value in outcomes) == 1
    session_id = next(str(value) for value in outcomes if value != 409)
    assert client.get(SESSIONS + "/" + session_id, headers=other).status_code == 404
    assert client.get(REPORT, headers=headers, params=PERIOD | {
        "source_id": a["id"], "compare_source_id": other_source["id"],
    }).status_code == 404
    result = report(client, headers)
    assert result["unallocated_operating_costs"] == "0.00"
    assert sum(Decimal(row["activity"]["assigned_operating_costs"] or 0) for row in result["platforms"]) == Decimal("35.11")
    write(client, headers, SESSIONS + "/" + session_id + "/void", {"confirmed": True, "version": 1}, status=200)
    assert report(client, headers)["unallocated_operating_costs"] == "35.11"
    assert client.get(SUMMARY, headers=headers).json() == pre


def test_actual_payout_delay_uses_completed_receipt_allocation(client):
    headers, source, connection = setup_worker(client)
    earning = ledger_entry(client, headers, "earnings", "2026-12-01", "220.01", source_id=source["id"],
                           deduction_amount="10.00", payout_at="2026-12-07T00:00:00+05:30")
    write(client, headers, SESSIONS, payload(source, earning_ids=[earning]))
    track = write(client, headers, API + "/settlements", {"earning_id": earning, "expected_amount": "210.01",
                                                           "due_date": "2026-12-07"})
    for day, value in (("2026-12-08", "100.01"), ("2026-12-09", "110.00")):
        ref = uuid4().hex
        candidate = ingest(client, headers, observation(source, connection, reference=ref, external_id=ref,
            source_id=None, economic_type="payout_receipt", amount=value, occurred_at=day + "T10:00:00+05:30"), ref)
        tx = decide(client, headers, candidate)["transaction_id"]
        track = write(client, headers, API + "/settlements/" + track["id"] + "/update", {
            "action": "receipt", "transaction_id": tx, "amount": value, "version": track["version"],
        }, status=200)
        activity = report(client, headers)["platforms"][0]["activity"]
        assert activity["gross_earned"] == "220.01"
        if day.endswith("08"):
            assert activity["payout_delay_samples"] == 0 and activity["median_days_after_due"] is None
    assert activity["payout_delay_samples"] == 1
    assert activity["median_days_after_due"] == "2"
