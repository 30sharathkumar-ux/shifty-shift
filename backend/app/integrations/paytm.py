"""Paytm partner payout adapter interface and sandbox/mock implementation (Section 14).

Defaults strictly to MockPayoutProvider (Demo simulation / Sandbox) until authorised
Paytm merchant/partner credentials and approval exist.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
import uuid

from app.core.config import get_settings
from app.schemas.safety import (
    PayoutStatusResponse,
    PayoutTransactionState,
    SamplePartnerIncentive,
)


class PayoutConfigurationError(RuntimeError):
    """Raised when live Paytm mode is requested without authorised credentials."""


@dataclass(frozen=True)
class PayoutRequest:
    worker_id: uuid.UUID
    incentive_id: str
    amount: Decimal
    currency: str
    simulate_failure: bool = False


class PayoutProvider(ABC):
    """Adapter contract from Section 14.6 of the ShiftShield blueprint."""

    @abstractmethod
    async def create_payout(self, request: PayoutRequest) -> PayoutStatusResponse:
        """Initiate a partner-approved payout and return explicit state."""

    @abstractmethod
    async def get_payout_status(
        self, provider_reference: str, worker_id: uuid.UUID
    ) -> PayoutStatusResponse | None:
        """Fetch current payout status scoped to the requesting worker."""


class MockPayoutProvider(PayoutProvider):
    """Clearly labelled sandbox/demo payout adapter for local development and hackathon demos."""

    def __init__(self) -> None:
        self._records: dict[str, PayoutStatusResponse] = {}

    async def create_payout(self, request: PayoutRequest) -> PayoutStatusResponse:
        ref = f"MOCK-PAYTM-{uuid.uuid4().hex[:10].upper()}"
        final_state = (
            PayoutTransactionState.FAILED
            if request.simulate_failure
            else PayoutTransactionState.SUCCESS
        )
        history = [
            PayoutTransactionState.DRAFT,
            PayoutTransactionState.AWAITING_APPROVAL,
            PayoutTransactionState.INITIATED,
            final_state,
        ]
        response = PayoutStatusResponse(
            provider_reference=ref,
            worker_id=request.worker_id,
            incentive_id=request.incentive_id,
            amount=request.amount,
            currency=request.currency,
            state=final_state,
            state_history=history,
            provider_mode="mock_sandbox",
            is_sandbox=True,
            disclaimer=(
                "Demo simulation / Sandbox only — no live Paytm payout or money transfer occurred."
            ),
            created_at=datetime.now(timezone.utc),
        )
        self._records[ref] = response
        return response

    async def get_payout_status(
        self, provider_reference: str, worker_id: uuid.UUID
    ) -> PayoutStatusResponse | None:
        record = self._records.get(provider_reference)
        if record is None or record.worker_id != worker_id:
            return None
        return record


class PaytmPayoutProvider(PayoutProvider):
    """Placeholder for future authorised Paytm partner payout integration."""

    async def create_payout(self, request: PayoutRequest) -> PayoutStatusResponse:
        raise PayoutConfigurationError(
            "Live PaytmPayoutProvider requires authorised Paytm partner credentials, merchant keys, "
            "and compliance approval. Set PAYOUT_PROVIDER_MODE=mock for sandbox demonstration."
        )

    async def get_payout_status(
        self, provider_reference: str, worker_id: uuid.UUID
    ) -> PayoutStatusResponse | None:
        raise PayoutConfigurationError(
            "Live PaytmPayoutProvider is not configured in this environment."
        )


_mock_provider = MockPayoutProvider()


def get_payout_provider() -> PayoutProvider:
    """Return configured payout provider, defaulting to MockPayoutProvider."""
    settings = get_settings()
    if settings.payout_provider_mode.strip().lower() == "paytm":
        return PaytmPayoutProvider()
    return _mock_provider


def get_sample_partner_incentives() -> list[SamplePartnerIncentive]:
    """Return illustrative sandbox partner-approved incentive events (Section 14.5)."""
    return [
        SamplePartnerIncentive(
            incentive_id="SIM-INC-RAIN-01",
            partner_name="QuickBite Delivery (Sandbox Partner)",
            title="Weekend Rain Surge Incentive (Demo Simulation)",
            amount=Decimal("450.00"),
            currency="INR",
            approval_status="partner_approved_sandbox",
            is_sandbox=True,
        ),
        SamplePartnerIncentive(
            incentive_id="SIM-INC-FUEL-02",
            partner_name="CityRide Cabs (Sandbox Partner)",
            title="EV/Fuel Shift Reimbursement (Demo Simulation)",
            amount=Decimal("300.00"),
            currency="INR",
            approval_status="partner_approved_sandbox",
            is_sandbox=True,
        ),
    ]
