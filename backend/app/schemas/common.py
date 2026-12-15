"""Shared enums, types, and money validators for ShiftShield schemas."""

from decimal import Decimal
from enum import Enum
from typing import Annotated

from pydantic import AfterValidator, Field


class WorkCategory(str, Enum):
    DELIVERY = "delivery"
    DRIVER = "driver"
    FREELANCER = "freelancer"
    HOME_SERVICE = "home_service"
    OTHER = "other"


class ConnectionType(str, Enum):
    MANUAL = "manual"
    CSV_IMPORT = "csv_import"
    AUTHORISED_API = "authorised_api"
    PARTNER_FEED = "partner_feed"


class VerificationStatus(str, Enum):
    MANUAL = "manual"
    IMPORTED = "imported"
    PARTNER_VERIFIED = "partner_verified"
    PENDING_REVIEW = "pending_review"


class DataProvenance(str, Enum):
    MANUAL = "manual"
    IMPORTED = "imported"
    PARTNER_VERIFIED = "partner_verified"
    ESTIMATED = "estimated"
    HYPOTHETICAL = "hypothetical"


class ExpenseType(str, Enum):
    WORK_RELATED = "work_related"
    HOUSEHOLD = "household"
    FINANCIAL_OBLIGATION = "financial_obligation"
    OTHER = "other"


class ExpenseSource(str, Enum):
    MANUAL = "manual"
    IMPORTED = "imported"
    VOICE_ENTRY = "voice_entry"


class ObligationCategory(str, Enum):
    RENT = "rent"
    EMI = "emi"
    UTILITY = "utility"
    BILL = "bill"
    FAMILY_COMMITMENT = "family_commitment"
    OTHER = "other"


class ObligationFrequency(str, Enum):
    ONE_TIME = "one_time"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    OTHER = "other"


class ObligationStatus(str, Enum):
    UPCOMING = "upcoming"
    PAID = "paid"
    OVERDUE = "overdue"
    PAUSED = "paused"


def _normalize_currency(value: str) -> str:
    cleaned = value.strip().upper()
    if len(cleaned) != 3 or not cleaned.isalpha():
        raise ValueError("Currency must be a 3-letter ISO code such as INR")
    return cleaned


CurrencyCode = Annotated[str, AfterValidator(_normalize_currency)]
NonNegativeMoney = Annotated[Decimal, Field(ge=Decimal("0.00"), max_digits=14, decimal_places=2)]
PositiveMoney = Annotated[Decimal, Field(gt=Decimal("0.00"), max_digits=14, decimal_places=2)]
