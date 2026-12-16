"""Deterministic What-If Financial Simulator (Sections 7.4, 9.5, 13.6)."""

from datetime import date, timedelta
from decimal import Decimal
import uuid

from sqlalchemy.orm import Session

from app.models.tables import ScenarioRun
from app.schemas.intelligence import (
    ScenarioComparisonOut,
    ScenarioInputLabel,
    WhatIfScenarioRequest,
)
from app.services.audit import record_audit_event
from app.services.financial_engine import (
    DetailedObligationInput,
    FinancialCalculationError,
    ReserveInput,
    quantize_money,
)


def _split_balance(raw_amount: Decimal) -> tuple[Decimal, Decimal, bool]:
    if raw_amount < Decimal("0.00"):
        return Decimal("0.00"), quantize_money(abs(raw_amount)), True
    return quantize_money(raw_amount), Decimal("0.00"), False


def run_what_if_calculation(
    *,
    worker_id: uuid.UUID,
    request: WhatIfScenarioRequest,
    obligations: list[DetailedObligationInput],
    reserves: list[ReserveInput],
    as_of_date: date | None = None,
) -> ScenarioComparisonOut:
    """Evaluate baseline vs hypothetical scenario using deterministic Decimal math."""
    expected_currency = request.currency.strip().upper()
    start = as_of_date or date.today()
    end = start + timedelta(days=request.period_days)

    if request.days_off > request.period_days:
        raise FinancialCalculationError(
            f"days_off ({request.days_off}) cannot exceed period_days ({request.period_days})"
        )

    known_essential_expenses = Decimal("0.00")
    for ob in obligations:
        if ob.currency.strip().upper() != expected_currency:
            raise FinancialCalculationError(
                f"Currency mismatch in obligations: expected {expected_currency}, found {ob.currency}"
            )
        if ob.is_essential and ob.status in {"upcoming", "overdue"} and start <= ob.due_date <= end:
            known_essential_expenses += ob.amount

    if request.chosen_reserve_override is not None:
        chosen_reserve = Decimal(request.chosen_reserve_override)
        reserve_provenance = "hypothetical"
    else:
        chosen_reserve = Decimal("0.00")
        for r in reserves:
            if r.currency.strip().upper() != expected_currency:
                raise FinancialCalculationError(
                    f"Currency mismatch in reserves: expected {expected_currency}, found {r.currency}"
                )
            chosen_reserve += r.target_amount
        reserve_provenance = "user_entered"

    baseline_income = Decimal(request.baseline_expected_income)
    available_cash = Decimal(request.available_cash)
    pending_settlements = Decimal(request.pending_settlements_amount)

    # Apply income modifiers deterministically (Section 13.6 + reduced demand + days_off + delayed payout)
    scenario_income = baseline_income * (Decimal("1.00") - (request.income_drop_pct / Decimal("100.00")))
    scenario_income = scenario_income * (Decimal("1.00") - (request.demand_drop_pct / Decimal("100.00")))
    if request.days_off > 0:
        working_ratio = Decimal(request.period_days - request.days_off) / Decimal(request.period_days)
        scenario_income = scenario_income * working_ratio
    scenario_income = (
        scenario_income
        + pending_settlements
        - Decimal(request.income_drop_amount)
        - Decimal(request.delayed_payout_amount)
    )
    if scenario_income < Decimal("0.00"):
        scenario_income = Decimal("0.00")

    additional_expenses = Decimal(request.unexpected_expense) + Decimal(request.new_recurring_expense)

    baseline_raw = (
        available_cash + baseline_income + pending_settlements - known_essential_expenses - chosen_reserve
    )
    scenario_raw = (
        available_cash
        + scenario_income
        - (known_essential_expenses + additional_expenses)
        - chosen_reserve
    )

    base_disc, base_shortfall, base_is_shortfall = _split_balance(baseline_raw)
    scen_disc, scen_shortfall, scen_is_shortfall = _split_balance(scenario_raw)
    net_impact_delta = quantize_money(scenario_raw - baseline_raw)

    input_labels = [
        ScenarioInputLabel(
            name="Available cash",
            value=f"{quantize_money(available_cash)} {expected_currency}",
            provenance=request.available_cash_provenance.value,
        ),
        ScenarioInputLabel(
            name=f"Baseline expected income ({request.period_days}d)",
            value=f"{quantize_money(baseline_income)} {expected_currency}",
            provenance=request.baseline_income_provenance.value,
        ),
        ScenarioInputLabel(
            name="Known essential obligations in window",
            value=f"{quantize_money(known_essential_expenses)} {expected_currency}",
            provenance="user_entered",
        ),
        ScenarioInputLabel(
            name="Emergency reserve target",
            value=f"{quantize_money(chosen_reserve)} {expected_currency}",
            provenance=reserve_provenance,
        ),
    ]
    if request.income_drop_pct > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical income drop",
                value=f"-{quantize_money(request.income_drop_pct)}%",
                provenance="hypothetical",
            )
        )
    if request.demand_drop_pct > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical reduced demand",
                value=f"-{quantize_money(request.demand_drop_pct)}%",
                provenance="hypothetical",
            )
        )
    if pending_settlements > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Pending settlements due in window",
                value=f"{quantize_money(pending_settlements)} {expected_currency}",
                provenance="imported",
            )
        )
    if request.income_drop_amount > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical fixed income reduction",
                value=f"-{quantize_money(request.income_drop_amount)} {expected_currency}",
                provenance="hypothetical",
            )
        )
    if request.days_off > 0:
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical days off",
                value=f"{request.days_off} of {request.period_days} days",
                provenance="hypothetical",
            )
        )
    if request.unexpected_expense > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical repair / unexpected expense",
                value=f"{quantize_money(request.unexpected_expense)} {expected_currency}",
                provenance="hypothetical",
            )
        )
    if request.new_recurring_expense > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical new recurring expense",
                value=f"{quantize_money(request.new_recurring_expense)} {expected_currency}",
                provenance="hypothetical",
            )
        )
    if request.delayed_payout_amount > Decimal("0.00"):
        input_labels.append(
            ScenarioInputLabel(
                name="Hypothetical delayed payout",
                value=f"{quantize_money(request.delayed_payout_amount)} {expected_currency}",
                provenance="hypothetical",
            )
        )

    assumptions = [
        f"Forecast window: {start.isoformat()} to {end.isoformat()} ({request.period_days} days).",
        "All scenario modifiers are hypothetical test inputs; no actual payment or transfer is executed and no ledger rows are mutated.",
        "Delayed payout removes the delayed amount from cash inflows within this forecast window.",
        "This simulation never suggests extra hours, speeding, or unsafe shifts to close a shortfall.",
    ]

    if scen_is_shortfall:
        protection_status = "shortfall_risk"
    elif scen_disc >= Decimal("500.00") or Decimal(request.protection_reserve_available) >= Decimal("500.00"):
        protection_status = "covered_buffer"
    else:
        protection_status = "thin_buffer"

    warnings: list[str] = []
    if known_essential_expenses == Decimal("0.00"):
        warnings.append(
            "No essential obligations were found inside this window; add rent/EMI dates for a fuller stress test."
        )
    if scen_is_shortfall:
        warnings.append(
            f"Under this scenario, funds fall short by {scen_shortfall} {expected_currency} after obligations and reserve."
        )

    formula_explanation = (
        f"Baseline: {quantize_money(available_cash)} + {quantize_money(baseline_income)} "
        f"- {quantize_money(known_essential_expenses)} - {quantize_money(chosen_reserve)} "
        f"= {quantize_money(baseline_raw)} {expected_currency}. "
        f"Scenario: {quantize_money(available_cash)} + {quantize_money(scenario_income)} "
        f"- ({quantize_money(known_essential_expenses)} + {quantize_money(additional_expenses)}) "
        f"- {quantize_money(chosen_reserve)} = {quantize_money(scenario_raw)} {expected_currency}."
    )

    return ScenarioComparisonOut(
        worker_id=worker_id,
        scenario_type=request.scenario_type,
        currency=expected_currency,
        period_days=request.period_days,
        baseline_expected_income=quantize_money(baseline_income),
        scenario_income=quantize_money(scenario_income),
        known_essential_expenses=quantize_money(known_essential_expenses),
        additional_scenario_expenses=quantize_money(additional_expenses),
        chosen_reserve=quantize_money(chosen_reserve),
        baseline_projected_discretionary=base_disc,
        baseline_shortfall=base_shortfall,
        baseline_is_shortfall=base_is_shortfall,
        scenario_projected_discretionary=scen_disc,
        scenario_shortfall=scen_shortfall,
        scenario_is_shortfall=scen_is_shortfall,
        net_impact_delta=net_impact_delta,
        formula_explanation=formula_explanation,
        pending_settlements_amount=quantize_money(pending_settlements),
        protection_status=protection_status,
        is_hypothetical=True,
        input_labels=input_labels,
        assumptions=assumptions,
        warnings=warnings,
    )


def persist_scenario_run(
    db: Session,
    *,
    request: WhatIfScenarioRequest,
    result: ScenarioComparisonOut,
) -> ScenarioComparisonOut:
    """Save a simulated scenario run to scenario_runs and append an audit event."""
    run = ScenarioRun(
        worker_id=result.worker_id,
        scenario_type=result.scenario_type,
        input_json=request.model_dump(mode="json"),
        result_json={
            "baseline_projected_discretionary": str(result.baseline_projected_discretionary),
            "baseline_shortfall": str(result.baseline_shortfall),
            "scenario_income": str(result.scenario_income),
            "scenario_projected_discretionary": str(result.scenario_projected_discretionary),
            "scenario_shortfall": str(result.scenario_shortfall),
            "scenario_is_shortfall": result.scenario_is_shortfall,
            "net_impact_delta": str(result.net_impact_delta),
        },
        assumptions_json={
            "assumptions": result.assumptions,
            "warnings": result.warnings,
        },
    )
    db.add(run)
    db.flush()

    record_audit_event(
        db,
        worker_id=result.worker_id,
        actor_type="worker",
        event_type="scenario_simulated",
        resource_type="scenario_run",
        resource_id=str(run.id),
        event_metadata={"scenario_type": result.scenario_type},
    )
    db.commit()
    db.refresh(run)

    return result.model_copy(update={"run_id": run.id, "created_at": run.created_at})
