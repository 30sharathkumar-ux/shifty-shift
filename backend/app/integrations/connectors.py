"""Bounded page contract. The runner alone owns cursor commits and retries."""
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.schemas.jobs import QueueEvent


class TransientFailure(Exception):
    pass


class PermanentFailure(Exception):
    pass


@dataclass(frozen=True)
class Page:
    events: list[QueueEvent]
    cursor: str | None


class Connector(Protocol):
    def sync(self, connection_id: UUID, cursor: str | None, attempt: int) -> Page: ...
    def health(self, cursor: str | None) -> tuple[bool, bool]: ...
    def revoke(self, connection_id: UUID) -> None: ...


class SyntheticConnector:
    """Two deterministic pages, with optional failure fixtures for the local demo."""
    def __init__(self, scenario: str):
        self.scenario = scenario

    def sync(self, connection_id, cursor, attempt):
        if self.scenario == "transient" and attempt == 1:
            raise TransientFailure()
        if self.scenario == "permanent" or not self.health(cursor)[0]:
            raise PermanentFailure()
        if cursor == "2":
            return Page([], cursor)
        common = dict(connection_id=connection_id, parser="fixture", currency="INR")
        if cursor is None:
            return Page([QueueEvent(
                **common, external_id="fixture-fuel-01", occurred_at="2026-12-13T08:15:00+05:30",
                amount="245.50", category="Fuel", expense_type="work_related",
                economic_type="expense", direction="debit",
            )], "1")
        return Page([QueueEvent(
            **common, external_id="fixture-receipt-02", occurred_at="2026-12-14T10:00:00+05:30",
            amount="850.00", economic_type="payout_receipt", direction="credit",
        )], "2")

    def health(self, cursor):
        return cursor in (None, "1", "2"), cursor in (None, "1")

    def revoke(self, connection_id):
        # No remote grant exists. Local cancellation is enforced by the caller.
        return None


def connector(provider: str, scenario: str = "normal") -> Connector:
    if provider != "synthetic":
        raise PermanentFailure()
    return SyntheticConnector(scenario)
