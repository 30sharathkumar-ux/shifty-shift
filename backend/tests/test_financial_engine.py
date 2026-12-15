"""Unit tests for deterministic net-earnings calculations (Section 13 & 24)."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

import pytest

from app.services.financial_engine import (
    DetailedObligationInput,
    EarningRecordInput,
    ExpenseRecordInput,
    FinancialCalculationError,
    ObligationInput,
    ReserveInput,
    calculate_cash_flow_estimate,
    calculate_net_earnings_summary,
    calculate_safe_to_spend,
)


def test_multi_source_net_earnings_and_expense_separation():
    worker_id = uuid.uuid4()
    delivery_id = uuid.uuid4()
    rides_id = uuid.uuid4()

    earnings = [
        EarningRecordInput(
            source_id=delivery_id,
            source_name="QuickBite",
            work_category="delivery",
            gross_amount=Decimal("900.00"),
            incentive_amount=Decimal("100.00"),
            tip_amount=Decimal("50.00"),
            deduction_amount=Decimal("45.00"),
            currency="INR",
            verification_status="imported",
            data_provenance="imported",
        ),
        EarningRecordInput(
            source_id=rides_id,
            source_name="CityRide",
            work_category="driver",
            gross_amount=Decimal("600.00"),
            incentive_amount=Decimal("0.00"),
            tip_amount=Decimal("25.00"),
            deduction_amount=Decimal("60.00"),
            currency="INR",
            verification_status="manual",
            data_provenance="manual",
        ),
    ]
    expenses = [
        ExpenseRecordInput(
            category="Fuel",
            amount=Decimal("180.00"),
            currency="INR",
            expense_type="work_related",
        ),
        ExpenseRecordInput(
            category="Food",
            amount=Decimal("70.00"),
            currency="INR",
            expense_type="household",
        ),
        ExpenseRecordInput(
            category="Loan repayment",
            amount=Decimal("300.00"),
            currency="INR",
            expense_type="financial_obligation",
        ),
    ]
    obligations = [
        ObligationInput(amount=Decimal("3800.00"), currency="INR", is_essential=True, status="upcoming"),
        ObligationInput(amount=Decimal("500.00"), currency="INR", is_essential=False, status="upcoming"),
        ObligationInput(amount=Decimal("1400.00"), currency="INR", is_essential=True, status="paid"),
    ]
    reserves = [
        ReserveInput(target_amount=Decimal("1000.00"), currency="INR"),
    ]

    summary = calculate_net_earnings_summary(
        worker_id=worker_id,
        earnings=earnings,
        expenses=expenses,
        obligations=obligations,
        reserves=reserves,
    )

    assert summary.gross_earnings == Decimal("1500.00")
    assert summary.total_incentives == Decimal("100.00")
    assert summary.total_tips == Decimal("75.00")
    assert summary.gross_recorded_income == Decimal("1675.00")
    assert summary.platform_deductions == Decimal("105.00")
    assert summary.recorded_work_expenses == Decimal("180.00")
    # 1675 - 105 - 180 = 1390.00 (household 70 & obligation 300 remain separate)
    assert summary.net_work_earnings == Decimal("1390.00")
    assert summary.recorded_household_expenses == Decimal("70.00")
    assert summary.recorded_financial_obligations_paid == Decimal("300.00")
    assert summary.upcoming_essential_obligations == Decimal("3800.00")
    assert summary.reserve_target_total == Decimal("1000.00")
    assert len(summary.source_breakdown) == 2
    assert any("self-reported" in w for w in summary.warnings)


def test_decimal_precision_without_float_drift():
    worker_id = uuid.uuid4()
    src_id = uuid.uuid4()
    earnings = [
        EarningRecordInput(
            source_id=src_id,
            source_name="Freelance",
            work_category="freelancer",
            gross_amount=Decimal("0.10"),
            incentive_amount=Decimal("0.20"),
            tip_amount=Decimal("0.00"),
            deduction_amount=Decimal("0.00"),
            currency="INR",
            verification_status="manual",
            data_provenance="manual",
        )
    ]
    summary = calculate_net_earnings_summary(worker_id=worker_id, earnings=earnings, expenses=[])
    assert summary.gross_recorded_income == Decimal("0.30")
    assert summary.net_work_earnings == Decimal("0.30")
    assert any("No work-related expenses" in w for w in summary.warnings)


def test_empty_records_warning():
    summary = calculate_net_earnings_summary(
        worker_id=uuid.uuid4(),
        earnings=[],
        expenses=[],
    )
    assert summary.gross_recorded_income == Decimal("0.00")
    assert summary.net_work_earnings == Decimal("0.00")
    assert any("No earnings records found" in w for w in summary.warnings)


def test_currency_mismatch_raises_error():
    worker_id = uuid.uuid4()
    src_id = uuid.uuid4()
    with pytest.raises(FinancialCalculationError, match="Currency mismatch"):
        calculate_net_earnings_summary(
            worker_id=worker_id,
            earnings=[
                EarningRecordInput(
                    source_id=src_id,
                    source_name="GlobalClient",
                    work_category="freelancer",
                    gross_amount=Decimal("100.00"),
                    incentive_amount=Decimal("0.00"),
                    tip_amount=Decimal("0.00"),
                    deduction_amount=Decimal("0.00"),
                    currency="USD",
                    verification_status="manual",
                    data_provenance="manual",
                )
            ],
            expenses=[],
            currency="INR",
        )


def test_negative_amount_raises_error():
    worker_id = uuid.uuid4()
    src_id = uuid.uuid4()
    with pytest.raises(FinancialCalculationError, match="cannot be negative"):
        calculate_net_earnings_summary(
            worker_id=worker_id,
            earnings=[
                EarningRecordInput(
                    source_id=src_id,
                    source_name="Delivery",
                    work_category="delivery",
                    gross_amount=Decimal("-50.00"),
                    incentive_amount=Decimal("0.00"),
                    tip_amount=Decimal("0.00"),
                    deduction_amount=Decimal("0.00"),
                    currency="INR",
                    verification_status="manual",
                    data_provenance="manual",
                )
            ],
            expenses=[],
        )


def test_safe_to_spend_matches_blueprint_example_and_filters_items():
    today = date(2026, 12, 12)
    obligations = [
        DetailedObligationInput(
            title="Rent",
            category="rent",
            amount=Decimal("3800.00"),
            currency="INR",
            due_date=today + timedelta(days=3),
            is_essential=True,
            status="upcoming",
        ),
        DetailedObligationInput(
            title="Vehicle EMI",
            category="emi",
            amount=Decimal("1400.00"),
            currency="INR",
            due_date=today + timedelta(days=5),
            is_essential=True,
            status="upcoming",
        ),
        DetailedObligationInput(
            title="Optional Entertainment",
            category="other",
            amount=Decimal("500.00"),
            currency="INR",
            due_date=today + timedelta(days=2),
            is_essential=False,
            status="upcoming",
        ),
        DetailedObligationInput(
            title="Next Month Bill",
            category="utility",
            amount=Decimal("900.00"),
            currency="INR",
            due_date=today + timedelta(days=25),
            is_essential=True,
            status="upcoming",
        ),
    ]

    result = calculate_safe_to_spend(
        worker_id=uuid.uuid4(),
        available_funds=Decimal("4500.00"),
        available_funds_provenance="manual",
        expected_income=Decimal("3000.00"),
        expected_income_provenance="estimated",
        obligations=obligations,
        reserves=[ReserveInput(target_amount=Decimal("1000.00"), currency="INR")],
        period_start=today,
        period_days=7,
    )

    # 4500 + 3000 - 5200 - 1000 = 1300.00
    assert result.known_essential_expenses == Decimal("5200.00")
    assert result.chosen_reserve == Decimal("1000.00")
    assert result.estimated_safe_to_spend == Decimal("1300.00")
    assert result.estimated_shortfall == Decimal("0.00")
    assert result.is_shortfall is False
    assert len(result.excluded_items) == 2
    assert any("not guaranteed" in w for w in result.warnings)


def test_safe_to_spend_shortfall_and_missing_obligations_warning():
    today = date(2026, 12, 12)
    shortfall_res = calculate_safe_to_spend(
        worker_id=uuid.uuid4(),
        available_funds=Decimal("1000.00"),
        available_funds_provenance="manual",
        expected_income=Decimal("500.00"),
        expected_income_provenance="estimated",
        obligations=[
            DetailedObligationInput(
                title="Rent",
                category="rent",
                amount=Decimal("5200.00"),
                currency="INR",
                due_date=today + timedelta(days=2),
                is_essential=True,
                status="upcoming",
            )
        ],
        reserves=[],
        chosen_reserve=Decimal("1000.00"),
        period_start=today,
        period_days=7,
    )
    assert shortfall_res.is_shortfall is True
    assert shortfall_res.estimated_safe_to_spend == Decimal("0.00")
    assert shortfall_res.estimated_shortfall == Decimal("4700.00")

    empty_obs_res = calculate_safe_to_spend(
        worker_id=uuid.uuid4(),
        available_funds=Decimal("2000.00"),
        available_funds_provenance="manual",
        expected_income=Decimal("0.00"),
        expected_income_provenance="manual",
        obligations=[],
        reserves=[],
        period_start=today,
        period_days=7,
    )
    assert any("No essential bills or obligations" in w for w in empty_obs_res.warnings)


def test_cash_flow_estimate_closing_funds():
    today = date(2026, 12, 12)
    cf = calculate_cash_flow_estimate(
        worker_id=uuid.uuid4(),
        opening_available_funds=Decimal("2000.00"),
        expected_inflows=Decimal("1500.00"),
        inflow_provenance="estimated",
        obligations=[
            DetailedObligationInput(
                title="Rent",
                category="rent",
                amount=Decimal("4000.00"),
                currency="INR",
                due_date=today + timedelta(days=3),
                is_essential=True,
                status="upcoming",
            ),
            DetailedObligationInput(
                title="Already Paid Bill",
                category="bill",
                amount=Decimal("800.00"),
                currency="INR",
                due_date=today + timedelta(days=2),
                is_essential=True,
                status="paid",
            ),
        ],
        period_start=today,
        period_days=7,
    )
    assert cf.expected_outflows == Decimal("4000.00")
    assert cf.estimated_closing_funds == Decimal("-500.00")
    assert any("negative" in w for w in cf.warnings)

