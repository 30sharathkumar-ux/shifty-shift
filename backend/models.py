from datetime import date, datetime
from decimal import Decimal as D
from typing import Annotated, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator


def today() -> date:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


Money = Annotated[D, Field(ge=0, max_digits=14, decimal_places=2)]
Label = Annotated[str, Field(min_length=1, max_length=60, pattern=r"^[^\x00-\x1f]+$")]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Confirm(Model):
    confirm: Literal[True]


class Profile(Model):
    name: Label
    language: Literal["English", "Kannada", "Hindi"] = "English"
    categories: list[Label] = Field(min_length=1, max_length=10)
    sources: list[Label] = Field(min_length=1, max_length=20)


class Signup(Confirm):
    profile: Profile | None = None
    demo: Literal["Ravi", "Meera", "Asha"] | None = None

    @model_validator(mode="after")
    def one(self):
        if bool(self.profile) == bool(self.demo):
            raise ValueError("Choose one profile")
        return self


class Session(Model):
    token: str


class Plan(Model):
    cash: Money | None = None
    expected: Money | None = None
    reserve: Money = D(0)


class Update(Plan, Confirm):
    pass


class Source(Confirm):
    name: Label


class Entry(Model):
    kind: Literal["income", "work", "household", "bill"]
    label: Label
    amount: Money = Field(gt=0)
    day: date
    source: Label | None = None
    tips: Money = D(0)
    bonus: Money = D(0)
    deduction: Money = D(0)
    payout: date | None = None
    frequency: Literal["once", "weekly", "monthly"] = "once"
    reference: Label | None = None
    currency: Literal["INR"] = "INR"

    @model_validator(mode="after")
    def valid(self):
        if self.kind == "income":
            if not self.source or self.deduction > self.amount + self.tips + self.bonus:
                raise ValueError("Check source and deductions")
        elif any((self.source, self.tips, self.bonus, self.deduction, self.payout)):
            raise ValueError("Income fields only")
        if self.kind != "bill" and (self.day > today() or self.frequency != "once"):
            raise ValueError("Only bills can be upcoming or recurring")
        return self


class Save(Confirm):
    scan: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    entry: Entry


class Record(Entry):
    id: UUID
    origin: Literal["manual", "imported", "synthetic", "ocr"]
    verification: Literal["unverified"]


class History(Model):
    action: str
    created_at: datetime


class State(Model):
    profile: Profile
    plan: Plan
    entries: list[Record]
    consent: bool
    audit: list[History]
    today: date


class Result(Model):
    message: str
