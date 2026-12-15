"""Generate deterministic, credential-free examples from the v1 wire models.

Run from backend with python -m scripts.ledger_fixtures.
"""

from datetime import timedelta
import json
from pathlib import Path
from uuid import UUID, uuid5

from app.models.ledger_backfill_v1 import KOLKATA
from app.schemas.ledger import (
    CandidateOut, CandidateReview, ConnectionCreate, ConnectionOut, EvidenceImport, EvidenceOut,
    TransactionOut,
)

OUTPUT = Path(__file__).resolve().parents[2] / "docs" / "fixtures" / "ledger-v1.json"


def examples() -> dict:
    worker, consent, connection, source, evidence, candidate, earning = (
        UUID(int=i) for i in range(1, 8)
    )
    request = ConnectionCreate(provider="synthetic", scope="fixture_import", consent_id=consent)
    connected = ConnectionOut(
        **request.model_dump(), id=connection, status="active", created_at="2026-12-13T04:00:00Z",
        expires_at=None, last_synced_at=None,
    )
    observation = EvidenceImport(
        connection_id=connection, source_id=source, external_id="fixture-001",
        amount="850.00", currency="INR", direction="credit", economic_type="earning",
        occurred_at="2026-12-14T00:00:00+05:30", masked_account="****0123",
        platform="Fictional Delivery", reference="DEMO-001",
    )
    observed = observation.occurred_at + timedelta(minutes=1)
    redacted = EvidenceOut(
        id=evidence, connection_id=connection, observed_at=observed, provenance="imported",
        parser_version="structured-v1", retain_until=observed + timedelta(days=30),
        sanitized_fields={"direction": "credit", "economic_type": "earning"},
    )
    pending = CandidateOut(
        **observation.model_dump(exclude={"connection_id", "external_id"}),
        id=candidate, evidence_id=evidence, confidence=None, validation_errors=[],
        review_state="pending", version=1, transaction_id=None,
    )
    event = TransactionOut(
        id=uuid5(worker, f"earning:{earning}"), economic_type="earning", direction="credit",
        amount=pending.amount, currency="INR", source_id=source, category=None, expense_type=None,
        incentive_amount="0.00", tip_amount="0.00", deduction_amount="0.00",
        occurred_at=pending.occurred_at, effective_date=pending.occurred_at.astimezone(KOLKATA).date(),
        payout_at=None, received_at=None, created_at=observed + timedelta(minutes=1),
        mode="synthetic", provenance="imported", verification_status="imported",
        review_state="confirmed", status="posted", voided_at=None,
        projection={"earning_id": earning, "expense_id": None},
    )
    confirmed = CandidateOut.model_validate(pending.model_dump() | {
        "version": 2, "review_state": "confirmed", "transaction_id": event.id,
    })
    models = {
        "create_connection": request,
        "connection": connected,
        "import_evidence": observation,
        "pending": pending,
        "review": CandidateReview(decision="confirm", version=1),
        "confirmed": confirmed,
        "transaction": event,
        "evidence": redacted,
    }
    return {name: model.model_dump(mode="json") for name, model in models.items()}


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(examples(), indent=2) + "\n", encoding="utf-8")
