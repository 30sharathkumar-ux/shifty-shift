"""What-If Financial Simulator API endpoints."""

from decimal import Decimal
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Obligation, SavingsGoal, ScenarioRun, Worker
from app.schemas.intelligence import (
    ScenarioComparisonOut,
    ScenarioRunOut,
    WhatIfScenarioRequest,
)
from app.services.financial_engine import (
    DetailedObligationInput,
    FinancialCalculationError,
    ReserveInput,
)
from app.services.scenarios import persist_scenario_run, run_what_if_calculation

router = APIRouter(prefix="/scenarios", tags=["scenarios"])


@router.post("/simulate", response_model=ScenarioComparisonOut)
def simulate_what_if_scenario(
    payload: WhatIfScenarioRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ScenarioComparisonOut:
    """Run a deterministic what-if simulation against the worker's obligations and reserves."""
    obligation_rows = db.scalars(
        select(Obligation).where(Obligation.worker_id == current_worker.id)
    ).all()
    reserve_rows = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()

    obligations = [
        DetailedObligationInput(
            title=r.title,
            category=r.category,
            amount=r.amount,
            currency=r.currency,
            due_date=r.due_date,
            is_essential=r.is_essential,
            status=r.status,
        )
        for r in obligation_rows
    ]
    reserves = [
        ReserveInput(
            target_amount=r.target_amount,
            currency=r.currency,
            goal_name=r.goal_name,
        )
        for r in reserve_rows
    ]

    try:
        comparison = run_what_if_calculation(
            worker_id=current_worker.id,
            request=payload,
            obligations=obligations,
            reserves=reserves,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if payload.persist_run:
        comparison = persist_scenario_run(db, request=payload, result=comparison)

    return comparison


@router.post("/runs/{run_id}/replay", response_model=ScenarioComparisonOut)
def replay_scenario_run(
    run_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ScenarioComparisonOut:
    """Deterministically replay a saved what-if scenario without mutating ledger records."""
    row = db.scalar(
        select(ScenarioRun).where(
            ScenarioRun.id == run_id,
            ScenarioRun.worker_id == current_worker.id,
        )
    )
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Scenario run not found")

    req = WhatIfScenarioRequest.model_validate(row.input_json).model_copy(
        update={"persist_run": False}
    )
    obligation_rows = db.scalars(
        select(Obligation).where(Obligation.worker_id == current_worker.id)
    ).all()
    reserve_rows = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()
    obligations = [
        DetailedObligationInput(
            title=r.title,
            category=r.category,
            amount=r.amount,
            currency=r.currency,
            due_date=r.due_date,
            is_essential=r.is_essential,
            status=r.status,
        )
        for r in obligation_rows
    ]
    reserves = [
        ReserveInput(
            target_amount=r.target_amount,
            currency=r.currency,
            goal_name=r.goal_name,
        )
        for r in reserve_rows
    ]
    return run_what_if_calculation(
        worker_id=current_worker.id,
        request=req,
        obligations=obligations,
        reserves=reserves,
    )


@router.get("", response_model=list[ScenarioRunOut])
def list_scenario_runs(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[ScenarioRunOut]:
    """List past what-if scenario runs for the authenticated worker."""
    rows = db.scalars(
        select(ScenarioRun)
        .where(ScenarioRun.worker_id == current_worker.id)
        .order_by(ScenarioRun.created_at.desc())
        .limit(25)
    ).all()
    return [ScenarioRunOut.model_validate(r) for r in rows]
