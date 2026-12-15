"""Exercise the same posted events through the summary and ledger drill-down."""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from app.models.ledger import CanonicalTransaction
from test_ingestion import db_session, runner
from test_ledger_contracts import API, TRANSACTIONS, decide, ingest, observation, setup_worker

SUMMARY = API + "/summary/recorded-activity"
PERIOD = {"start_date": "2026-12-14", "end_date": "2026-12-14"}
START = "2026-12-13T18:30:00Z"


def earnings(client, headers, source, **fields):
    response = client.post(API + "/earnings", headers=headers, json={
        "source_id": source["id"], "earned_at": START, "gross_amount": "1500.01",
        "incentive_amount": "200.00", "tip_amount": "99.99", "deduction_amount": "100.00",
    } | fields)
    assert response.status_code == 201, response.text


def expense(client, headers, kind, amount, **fields):
    response = client.post(API + "/expenses", headers=headers, json={
        "amount": amount, "expense_type": kind, "category": "Synthetic expense", "spent_at": START,
    } | fields)
    assert response.status_code == 201, response.text


def observe(client, headers, source, connection, **fields):
    key = uuid4().hex
    return ingest(client, headers, observation(source, connection,
        source_id=None, external_id=key, economic_type="payout_receipt") | fields, key)


def summary(client, headers, **filters):
    response = client.get(SUMMARY, params=PERIOD | filters, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def drill(client, headers, metric, **filters):
    response = client.get(SUMMARY + "/transactions", params=PERIOD | {"metric": metric} | filters, headers=headers)
    assert response.status_code == 200, response.text
    return response.json()


def test_exact_true_earnings_fixture_reconciliation_and_drilldown(client):
    headers, source, connection = setup_worker(client)
    earnings(client, headers, source, payout_at="2026-12-14T12:00:00+05:30")
    expense(client, headers, "work_related", "400.00")
    expense(client, headers, "household", "300.00")
    distinct_worker, other_source, _ = setup_worker(client, "activity-other")
    earnings(client, distinct_worker, other_source)
    before_receipts = summary(client, headers)
    assert before_receipts["received_cash"] == {"amount": None, "coverage": "unknown"}
    assert before_receipts["remaining_recorded_cash"]["amount"] is None

    receipts = [observe(client, headers, source, connection, amount="1700.00") for _ in range(3)]
    tx_ids = {decide(client, headers, row)["transaction_id"] for row in receipts}
    assert len(tx_ids) == 1
    tx_id, = tx_ids
    before = summary(client, headers)
    earning = next(tx for tx in client.get(TRANSACTIONS, headers=headers).json() if tx["economic_type"] == "earning")
    allocation = client.get(API + "/reconciliation/conflicts", headers=headers).json()
    response = client.post(API + "/reconciliation/resolve", headers=headers | {"Idempotency-Key": "partial-receipt"},
        json={"action": "allocate", "earning_id": earning["id"], "receipt_id": tx_id,
              "amount": "600.01", "revision": allocation["revision"]})
    assert response.status_code == 200, response.text
    assert summary(client, headers) == before

    for key, value in {
        "earned_income": "1800.00", "work_costs": "500.00", "net_work_earnings": "1300.00",
        "personal_spending": "300.00", "received_cash": "1700.00", "remaining_recorded_cash": "1000.00",
    }.items():
        assert before[key] == {"amount": value, "coverage": "recorded_only"}
        assert all(row["date"] == PERIOD["start_date"] for row in drill(client, headers, key))
    assert before["missing_inputs"] == []
    assert (before["base_earnings"], before["incentives"], before["tips"]) == ("1500.01", "200.00", "99.99")
    assert (before["recorded_platform_deductions"], before["recorded_work_expenses"]) == ("100.00", "400.00")
    assert {row["contribution"] for row in drill(client, headers, "work_costs")} == {"400.00", "100.00"}
    assert {row["contribution"] for row in drill(client, headers, "net_work_earnings")} == {"1700.00", "-400.00"}
    assert [row["transaction_id"] for row in drill(client, headers, "received_cash")] == [tx_id]
    assert len(drill(client, headers, "remaining_recorded_cash", limit=1, offset=2)) == 1
    assert drill(client, distinct_worker, "received_cash") == []


def test_dates_unknown_costs_and_currency_scope(client, runner):
    headers, source, connection = setup_worker(client)
    earnings(client, headers, source, deduction_amount="0.00", payout_at="2026-12-14T12:00:00+05:30")
    earnings(client, headers, source, earned_at="2026-12-14T18:30:00Z")
    earnings(client, headers, source, data_provenance="hypothetical")
    expense(client, headers, "work_related", "1.09", spent_at="2026-12-13T18:29:59Z")
    expense(client, headers, "work_related", "20.00", currency="USD")
    future = observe(client, headers, source, connection, amount="15.05", occurred_at="2026-12-13T11:00:00Z")
    tx = decide(client, headers, future)["transaction_id"]
    with runner() as db:
        row = db.get(CanonicalTransaction, UUID(tx))
        row.received_at = datetime(2026, 12, 13, 20, tzinfo=timezone.utc)
        db.commit()
    one_day = summary(client, headers)
    assert one_day["earned_income"]["amount"] == "1800.00"
    assert one_day["received_cash"]["amount"] == "15.05"
    assert one_day["work_costs"]["amount"] is None
    assert one_day["net_work_earnings"]["amount"] is None
    assert one_day["personal_spending"]["amount"] is None
    assert one_day["remaining_recorded_cash"]["amount"] is None
    assert "work_expenses" in one_day["missing_inputs"]
    assert drill(client, headers, "work_costs") == []
    assert drill(client, headers, "received_cash", start_date="2026-12-13", end_date="2026-12-13") == []
    assert summary(client, headers, currency="usd")["work_costs"]["amount"] == "20.00"
    for params in ({"start_date": "2025-12-13"}, {"end_date": "2026-12-13"}, {"start_date": "tomorrow"}):
        assert client.get(SUMMARY, headers=headers, params=PERIOD | params).status_code == 422


def test_cash_only_adjustments_and_void_exclusion(client):
    headers, source, connection = setup_worker(client)
    expense(client, headers, "household", "30.02")
    expense_id, = [row["id"] for row in client.get(API + "/expenses", headers=headers).json()]
    for kind, direction, value in (
        ("refund", "credit", "15.01"), ("reversal", "debit", "10.02"),
        ("loan_proceeds", "credit", "25.03"), ("loan_repayment", "debit", "8.04"), ("transfer", "debit", "25.00"),
    ):
        decide(client, headers, observe(client, headers, source, connection,
            economic_type=kind, direction=direction, amount=value))
    # A pending credit has no financial effect.
    observe(client, headers, source, connection, amount="1000.00")
    actual = summary(client, headers)
    assert actual["earned_income"]["amount"] is None
    assert actual["received_cash"]["amount"] is None
    assert actual["cash_adjustments"] == "21.98"
    assert actual["remaining_recorded_cash"]["amount"] == "-8.04"
    assert len(drill(client, headers, "remaining_recorded_cash")) == 5
    assert client.delete(API + "/expenses/" + expense_id, headers=headers).status_code == 204
    assert summary(client, headers)["remaining_recorded_cash"]["amount"] == "21.98"
    assert drill(client, headers, "personal_spending") == []
