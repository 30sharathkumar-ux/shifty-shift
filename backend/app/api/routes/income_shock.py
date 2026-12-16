"""Income Shock Radar API endpoints."""

from decimal import Decimal
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, FinancialAlert, Obligation, SavingsGoal, Worker
from app.schemas.intelligence import (
    FinancialAlertOut,
    IncomeShockAnalysisOut,
    IncomeShockAnalyzeRequest,
)
from app.services.audit import record_audit_event
from app.services.financial_engine import FinancialCalculationError
from app.services.income_shock import (
    DailyEarningPoint,
    ShockObligationPoint,
    evaluate_income_shock,
    persist_shock_alert_if_needed,
)

router = APIRouter(prefix="/income-shock", tags=["income-shock"])


@router.post("/analyze", response_model=IncomeShockAnalysisOut)
def analyze_income_shock(
    payload: IncomeShockAnalyzeRequest | None = None,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> IncomeShockAnalysisOut:
    """Analyze recent earnings vs personal baseline and check upcoming obligations."""
    req = payload or IncomeShockAnalyzeRequest()

    earning_rows = db.scalars(
        select(Earning).where(Earning.worker_id == current_worker.id)
    ).all()
    obligation_rows = db.scalars(
        select(Obligation).where(Obligation.worker_id == current_worker.id)
    ).all()
    reserve_rows = db.scalars(
        select(SavingsGoal).where(SavingsGoal.worker_id == current_worker.id)
    ).all()
    reserve_saved = sum(
        (r.current_amount for r in reserve_rows if r.currency == req.currency),
        Decimal("0.00"),
    )

    daily_points = [
        DailyEarningPoint(
            earned_date=row.earned_at.date(),
            net_of_deductions_amount=max(
                Decimal("0.00"),
                row.gross_amount + row.incentive_amount + row.tip_amount - row.deduction_amount,
            ),
            currency=row.currency,
        )
        for row in earning_rows
    ]
    ob_points = [
        ShockObligationPoint(
            id=row.id,
            title=row.title,
            category=row.category,
            amount=row.amount,
            currency=row.currency,
            due_date=row.due_date,
            is_essential=row.is_essential,
            status=row.status,
        )
        for row in obligation_rows
    ]

    drop_threshold = (
        req.drop_threshold_pct
        if req.drop_threshold_pct is not None
        else current_worker.shock_drop_threshold_pct
    )
    horizon_days = (
        req.obligation_horizon_days
        if req.obligation_horizon_days is not None
        else current_worker.obligation_horizon_days
    )

    try:
        analysis = evaluate_income_shock(
            worker_id=current_worker.id,
            earnings=daily_points,
            obligations=ob_points,
            as_of_date=req.as_of_date,
            recent_days=req.recent_days,
            baseline_days=req.baseline_days,
            drop_threshold_pct=drop_threshold,
            min_baseline_active_days=req.min_baseline_active_days,
            min_recent_active_days=req.min_recent_active_days,
            obligation_horizon_days=horizon_days,
            currency=req.currency,
            is_synthetic_profile=current_worker.is_synthetic,
            total_reserve_saved=reserve_saved,
        )
    except FinancialCalculationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    if req.persist_alert and analysis.alert_triggered:
        alert_id, alert_status = persist_shock_alert_if_needed(db, analysis=analysis)
        analysis = analysis.model_copy(
            update={"alert_id": alert_id, "alert_status": alert_status}
        )

    return analysis


@router.get("/alerts", response_model=list[FinancialAlertOut])
def list_financial_alerts(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[FinancialAlertOut]:
    """List persisted financial alerts for the authenticated worker."""
    rows = db.scalars(
        select(FinancialAlert)
        .where(FinancialAlert.worker_id == current_worker.id)
        .order_by(FinancialAlert.created_at.desc())
    ).all()
    return [FinancialAlertOut.model_validate(r) for r in rows]


@router.patch("/alerts/{alert_id}/dismiss", response_model=FinancialAlertOut)
def dismiss_financial_alert(
    alert_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> FinancialAlertOut:
    """Dismiss a financial alert owned by the authenticated worker."""
    alert = db.get(FinancialAlert, alert_id)
    if alert is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Alert not found")
    ensure_worker_access(alert.worker_id, current_worker)

    alert.status = "dismissed"
    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="financial_alert_dismissed",
        resource_type="financial_alert",
        resource_id=str(alert.id),
    )
    db.commit()
    db.refresh(alert)
    return FinancialAlertOut.model_validate(alert)
