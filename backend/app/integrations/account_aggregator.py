"""Provider-neutral retrieval boundary. The only transport is an offline fixture."""

from dataclasses import dataclass
from datetime import date, datetime
from hashlib import sha256
from typing import Literal, Protocol
from uuid import UUID

from pydantic import Field

from app.integrations.connectors import Page, PermanentFailure
from app.models.tables import utcnow
from app.schemas.bank import BankRow, StrictModel
from app.services.bank_statements import bank_event, classify


@dataclass(frozen=True)
class DepositGrant:
    id: UUID
    worker_id: UUID
    from_date: date
    to_date: date
    expires_at: datetime


class DepositPage(StrictModel):
    consent_id: UUID
    worker_id: UUID
    account_id: str = Field(pattern=r"^DEMO-[A-Z0-9-]{1,32}$")
    masked_account: str = Field(pattern=r"^\*{4}[0-9]{4}$")
    availability: Literal["partial", "complete"]
    rows: list[BankRow] = Field(max_length=100)


class DepositProvider(Protocol):
    def fetch(self, grant: DepositGrant, cursor: str | None) -> DepositPage: ...


class MockDepositProvider:
    def fetch(self, grant: DepositGrant, cursor: str | None) -> DepositPage:
        if cursor not in {None, "partial"}:
            raise PermanentFailure()
        first = cursor is None
        return DepositPage(
            consent_id=grant.id, worker_id=grant.worker_id,
            account_id="DEMO-AA-DEPOSITS", masked_account="****9017",
            availability="partial" if first else "complete",
            rows=[BankRow(
                transaction_date=grant.from_date, value_date=grant.from_date,
                description="QuickBite delivery payout" if first else "Store refund",
                amount="850.25" if first else "12.05", direction="credit",
                reference=f"AA-{grant.from_date:%Y%m%d}-{'PAYOUT' if first else 'REFUND'}",
            )],
        )


def collect_deposits(provider: DepositProvider, grant: DepositGrant, connection_id: UUID, cursor: str | None) -> Page:
    if grant.expires_at <= utcnow() or cursor not in {None, "partial", "complete"}:
        raise PermanentFailure()
    if cursor == "complete":
        return Page([], cursor)
    page = provider.fetch(grant, cursor)
    if (page.consent_id != grant.id or page.worker_id != grant.worker_id
            or any(not grant.from_date <= row.transaction_date <= grant.to_date for row in page.rows)
            or len({(row.reference.upper(), row.direction) for row in page.rows}) != len(page.rows)):
        raise PermanentFailure()
    identity = sha256(f"{page.account_id}:{page.masked_account}".encode()).hexdigest()
    events = [
        bank_event(connection_id, classify(row.model_copy(update={"reference": row.reference.upper()})),
                   page.masked_account, identity, "simulated_aa")
        for row in page.rows
    ]
    return Page(events, page.availability)
