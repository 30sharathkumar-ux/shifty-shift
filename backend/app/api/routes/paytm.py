"""Paytm partner payout adapter endpoints (Mock / Sandbox by default)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.integrations.paytm import (
    PayoutConfigurationError,
    PayoutRequest,
    get_payout_provider,
    get_sample_partner_incentives,
)
from app.models.tables import Worker
from app.schemas.safety import (
    PayoutCreateRequest,
    PayoutStatusResponse,
    SamplePartnerIncentive,
)
from app.services.audit import record_audit_event

router = APIRouter(prefix="/integrations/paytm", tags=["paytm-adapter"])


@router.get("/sample-incentives", response_model=list[SamplePartnerIncentive])
def list_sample_incentives(
    _current_worker: Worker = Depends(get_current_worker),
) -> list[SamplePartnerIncentive]:
    """Return clearly labelled sandbox partner incentive events for demo purposes."""
    return get_sample_partner_incentives()


@router.post("/payouts", response_model=PayoutStatusResponse, status_code=status.HTTP_201_CREATED)
async def create_sandbox_payout(
    payload: PayoutCreateRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> PayoutStatusResponse:
    """Initiate a sandbox/mock partner payout after explicit user confirmation."""
    if not payload.user_confirmed:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Explicit user_confirmed=true is required before initiating a payout request",
        )

    provider = get_payout_provider()
    try:
        result = await provider.create_payout(
            PayoutRequest(
                worker_id=current_worker.id,
                incentive_id=payload.incentive_id,
                amount=payload.amount,
                currency=payload.currency,
                simulate_failure=payload.simulate_failure,
            )
        )
    except PayoutConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="sandbox_payout_requested",
        resource_type="payout",
        resource_id=result.provider_reference,
        event_metadata={
            "incentive_id": result.incentive_id,
            "state": result.state.value,
            "is_sandbox": result.is_sandbox,
        },
    )
    db.commit()
    return result


@router.get("/payouts/{provider_reference}", response_model=PayoutStatusResponse)
async def get_sandbox_payout_status(
    provider_reference: str,
    current_worker: Worker = Depends(get_current_worker),
) -> PayoutStatusResponse:
    """Retrieve payout status scoped strictly to the requesting worker."""
    provider = get_payout_provider()
    try:
        record = await provider.get_payout_status(provider_reference, current_worker.id)
    except PayoutConfigurationError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Payout reference not found for worker",
        )
    return record
