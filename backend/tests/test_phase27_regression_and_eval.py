"""Phase 27 Full Regression & Synthetic AI Evaluation Suite (reproducible offline)."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from app.models.ledger_backfill_v1 import KOLKATA
from app.services.audit import redact_metadata
from app.services.financial_engine import (
    ActivityPosting,
    calculate_recorded_activity,
    quantize_money,
)
from app.services.financial_extraction import bank_label
from app.services.forecasting import (
    ForecastEarningPoint,
    ForecastExpensePoint,
    generate_forecast,
)
from app.services.scamshield import analyze_suspicious_message


SYNTHETIC_SCAMSHIELD_EVAL_V1 = [
    ("Please enter your UPI PIN to receive instant Rs 2000 cashback", True),
    ("Pay Rs 499 registration fee to unlock your Swiggy payout", True),
    ("Urgent KYC blocked click http://fake-kyc.example/verify OTP 8821", True),
    ("You earned Rs 850.00 today on Zomato from 12 trips.", False),
    ("Scheduled payout of Rs 1,240.50 settled cleanly on 2026-12-10.", False),
    ("Remember to check fuel expense receipts before filing taxes.", False),
]


def test_decimal_paise_precision_and_kolkata_midnight_boundaries():
    assert quantize_money(Decimal("0.004")) == Decimal("0.00")
    assert quantize_money(Decimal("0.005")) == Decimal("0.01")
    assert quantize_money(Decimal("123456.789")) == Decimal("123456.79")

    # 2026-12-10 19:00 UTC is 2026-12-11 00:30 IST (+05:30)
    utc_late = datetime(2026, 12, 10, 19, 0, tzinfo=timezone.utc)
    ist_date = utc_late.astimezone(KOLKATA).date()
    assert ist_date == date(2026, 12, 11)

    p1 = ActivityPosting(
        economic_type="earning",
        direction="credit",
        amount=Decimal("0.01"),
        currency="INR",
        expense_type=None,
        deduction_amount=Decimal("0.00"),
        incentive_amount=Decimal("0.00"),
        tip_amount=Decimal("0.00"),
    )
    p2 = ActivityPosting(
        economic_type="expense",
        direction="debit",
        amount=Decimal("0.01"),
        currency="INR",
        expense_type="work_related",
        deduction_amount=Decimal("0.00"),
        incentive_amount=Decimal("0.00"),
        tip_amount=Decimal("0.00"),
    )
    act = calculate_recorded_activity([p1, p2], start_date=ist_date, end_date=ist_date, currency="INR")
    assert act.earned_income.amount == Decimal("0.01")
    assert act.work_costs.amount == Decimal("0.01")
    assert act.net_work_earnings.amount == Decimal("0.00")


def test_synthetic_scamshield_classification_eval_v1():
    tp = fp = fn = tn = 0
    for text, expected_flag in SYNTHETIC_SCAMSHIELD_EVAL_V1:
        res = analyze_suspicious_message(text)
        assert res.is_guaranteed_safe is False
        flagged = res.assessment_status in ("high_risk", "caution") or len(res.indicators) > 0
        if expected_flag and flagged:
            tp += 1
        elif expected_flag and not flagged:
            fn += 1
        elif not expected_flag and flagged:
            fp += 1
        else:
            tn += 1

    assert fn == 0, f"Synthetic scam evaluation missed {fn} malicious message(s)"
    assert fp == 0, f"Synthetic benign evaluation falsely flagged {fp} safe message(s)"
    assert tp == 3 and tn == 3


def test_forecast_backtest_honesty_and_insufficient_data_abstention():
    import uuid

    wid = uuid.uuid4()
    start = date(2026, 11, 1)
    # 12 active days synthetic pattern
    earnings = [
        ForecastEarningPoint(
            earned_date=start + timedelta(days=i),
            net_of_deductions=Decimal("900.00") + Decimal(str((i % 3) * 50)),
            currency="INR",
        )
        for i in range(12)
    ]
    expenses = [
        ForecastExpensePoint(
            spent_date=start + timedelta(days=i),
            amount=Decimal("200.00"),
            expense_type="work_related",
            currency="INR",
        )
        for i in range(12)
    ]
    ok_fc = generate_forecast(
        worker_id=wid,
        is_synthetic=True,
        horizon_days=7,
        currency="INR",
        earnings=earnings,
        expenses=expenses,
        pending_settlements=[],
        obligations=[],
        as_of_date=start + timedelta(days=11),
    )
    assert ok_fc.status == "ready"
    assert len(ok_fc.baseline_comparisons) >= 1
    assert ok_fc.baseline_comparisons[0].mae >= Decimal("0.00")
    assert ok_fc.income_band.horizon_expected > Decimal("0.00")

    # Sparse history (< minimum active days) falls back honestly without overclaiming ready backtest
    sparse_fc = generate_forecast(
        worker_id=wid,
        is_synthetic=True,
        horizon_days=14,
        currency="INR",
        earnings=earnings[:1],
        expenses=[],
        pending_settlements=[],
        obligations=[],
        as_of_date=start + timedelta(days=2),
    )
    assert sparse_fc.status in ("sparse_fallback", "disabled_inadequate_quality")


def test_classification_eval_and_idempotency_replay(client):
    assert bank_label("Zomato payout settlement UTR123", "credit")[0] == "gig_payout"
    assert bank_label("Own account self transfer", "debit")[0] == "internal_transfer"
    assert bank_label("Loan disbursal instant credit", "credit")[0] == "loan_proceeds"
    assert bank_label("Merchant refund processed", "credit")[0] == "refund"
    assert bank_label("Swiggy settlement failed reversed", "credit")[0] == "failed"

    redacted = redact_metadata({"access_token": "secret123", "source": "gmail"})
    assert redacted["access_token"] != "secret123"
    assert redacted["source"] == "gmail"

    w = client.post(
        "/api/v1/workers",
        json={"name": "Idem Eval", "external_auth_id": "p27-idem", "is_synthetic": True},
    ).json()
    headers = {"Authorization": f"Bearer {w['access_token']}"}
    src = client.post(
        "/api/v1/sources",
        headers=headers,
        json={"source_name": "Zomato", "work_category": "delivery"},
    ).json()

    payload = {
        "source_id": src["id"],
        "gross_amount": "850.00",
        "earned_at": "2026-12-12T10:00:00Z",
    }
    r1 = client.post("/api/v1/earnings", headers={**headers, "Idempotency-Key": "p27-replay-1"}, json=payload)
    r2 = client.post("/api/v1/earnings", headers={**headers, "Idempotency-Key": "p27-replay-1"}, json=payload)
    assert r1.status_code == 201 and r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]
    rows = client.get("/api/v1/earnings", headers=headers).json()
    assert len(rows) == 1
