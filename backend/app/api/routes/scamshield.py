"""ScamShield suspicious-message analysis endpoint."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.safety import ScamShieldAnalyzeRequest, ScamShieldAnalyzeResponse
from app.services.audit import record_audit_event
from app.services.scamshield import analyze_suspicious_message

router = APIRouter(prefix="/scamshield", tags=["scamshield"])


@router.post("/analyze", response_model=ScamShieldAnalyzeResponse)
def analyze_message(
    payload: ScamShieldAnalyzeRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> ScamShieldAnalyzeResponse:
    """Analyze pasted message text for common scam indicators without guaranteeing safety."""
    result = analyze_suspicious_message(payload.message_text)

    # Record only non-sensitive metadata (never log potential OTP/credential text)
    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="scamshield_analyzed",
        resource_type="scamshield",
        event_metadata={
            "assessment_status": result.assessment_status,
            "indicator_codes": [i.code for i in result.indicators],
        },
    )
    db.commit()
    return result
