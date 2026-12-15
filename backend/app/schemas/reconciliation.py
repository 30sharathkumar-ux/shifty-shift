"""All reconciliation decisions are scoped by the authenticated worker."""
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.schemas.bank import Money, StrictModel
from app.schemas.financial_extraction import CorrectionLabel


class Match(StrictModel):
    transaction_id: UUID
    method: Literal["exact", "review", "collision"]
    points: int
    reasons: list[str]
    amount: str
    occurred_at: datetime
    origin: str
    reference_suffix: str | None
    counterparty: str | None
    linkable: bool


class Review(StrictModel):
    candidate_id: UUID
    amount: str
    occurred_at: datetime
    economic_type: str
    direction: str
    origin: str
    reference_suffix: str | None
    counterparty: str | None
    matches: list[Match]


class Decision(StrictModel):
    revision: int = Field(ge=0, strict=True)


class ResolvePending(Decision):
    action: Literal["link", "separate"]
    candidate_id: UUID
    transaction_id: UUID | None = None
    correction: CorrectionLabel | None = None
    allow_evaluation: bool = Field(default=False, strict=True)

    @model_validator(mode="after")
    def valid(self):
        if (self.action == "link") != bool(self.transaction_id) or (self.allow_evaluation and not self.correction):
            raise ValueError("Invalid pending decision")
        return self


class Move(Decision):
    action: Literal["merge", "split", "relink"]
    candidate_id: UUID
    transaction_id: UUID | None = None

    @model_validator(mode="after")
    def valid(self):
        if (self.action == "split") == bool(self.transaction_id):
            raise ValueError("Expected a target only for merge or relink")
        return self


class Correct(Decision):
    action: Literal["correct"]
    candidate_id: UUID
    classification: CorrectionLabel | Literal["original"]


class Allocate(Decision):
    action: Literal["allocate"]
    earning_id: UUID
    receipt_id: UUID
    amount: Money  # Absolute allocation. Zero releases the pair.


Resolution = Annotated[ResolvePending | Move | Correct | Allocate, Field(discriminator="action")]


class Change(StrictModel):
    revision: int
    action: str
    candidate_id: UUID | None
    previous_id: UUID | None
    transaction_id: UUID
    amount: str | None
    explanation: list[str]
    created_at: datetime


class Group(StrictModel):
    transaction_id: UUID
    economic_type: str
    category: str | None
    amount: str
    currency: str
    direction: str
    occurred_at: datetime
    observations: list[Review]
    capacity: str | None
    allocated: str
    can_split: bool
    corrections: list[str]


class Allocation(StrictModel):
    earning_id: UUID
    receipt_id: UUID
    amount: str


class Workspace(StrictModel):
    revision: int
    conflicts: list[Review]
    groups: list[Group]
    allocations: list[Allocation]
    history: list[Change]
    more: bool
