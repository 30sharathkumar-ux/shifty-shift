import re
from typing import Literal, Protocol
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from pydantic import Field

from . import db
from .models import Confirm, Model


class Message(Model):
    text: str = Field(min_length=1, max_length=2000)


class Assessment(Model):
    indicators: list[str]
    guidance: str


router = APIRouter(prefix="/api")


@router.post("/scan")
def scan(body: Message, ctx: db.WorkerContext) -> Assessment:
    patterns = [
        (
            r"\b(otp|pin|password|passcode)\b",
            "Mentions private credentials. Never share codes.",
        ),
        (
            r"unblock|unlock|suspend|block(?:ed)?|deactivat",
            "Threatens account access or offers to restore it.",
        ),
        (
            r"\b(pay|send|deposit|fee)\b|₹",
            "Mentions money. Check any request independently.",
        ),
        (r"urgent|immediately|within \d+", "Creates time pressure."),
        (r"https?://|www\.", "Includes a link that could lead outside the service."),
    ]
    return Assessment(
        indicators=[
            reason
            for pattern, reason in patterns
            if re.search(pattern, body.text, re.IGNORECASE)
        ],
        guidance="Text clues cannot verify safety. Avoid links and payments. Check the official app independently and report suspicious messages through its support channel.",
    )


class Request(Confirm):
    fail: bool = False


class Step(Confirm):
    reference: UUID


class Payout(Model):
    reference: UUID
    mode: Literal["Demo simulation"] = "Demo simulation"
    amount: Literal["250 INR"] = "250 INR"
    status: Literal["requested", "approved", "initiated", "success", "failed"]
    fail: bool


class PayoutProvider(Protocol):
    def create_payout(self, body: Request) -> Payout: ...
    def get_payout_status(self, reference: UUID) -> Payout: ...


class MockPayoutProvider:
    def __init__(self, c, w):
        self.c, self.w = c, w

    def record(self, p: Payout) -> Payout:
        db.audit(
            self.c, self.w, "Demo incentive · " + p.status, **p.model_dump(mode="json")
        )
        return p

    def create_payout(self, body: Request) -> Payout:
        return self.record(
            Payout(reference=uuid4(), status="requested", fail=body.fail)
        )

    def get_payout_status(self, reference: UUID) -> Payout:
        row = self.c.execute(
            "select details from events where worker=%s and details->>'reference'=%s order by created_at desc limit 1",
            (self.w, str(reference)),
        ).fetchone()
        if not row:
            raise HTTPException(404, "Unknown demo request")
        return Payout(**row["details"])

    def advance(self, reference: UUID) -> Payout:
        p = self.get_payout_status(reference)
        if p.status in ("success", "failed"):
            return p
        p.status = {
            "requested": "approved",
            "approved": "initiated",
            "initiated": "failed" if p.fail else "success",
        }[p.status]
        return self.record(p)


@router.post("/payout")
def request(body: Request, ctx: db.WorkerContext) -> Payout:
    return MockPayoutProvider(*ctx).create_payout(body)


@router.post("/advance")
def advance(body: Step, ctx: db.WorkerContext) -> Payout:
    return MockPayoutProvider(*ctx).advance(body.reference)


@router.get("/payout/{reference}")
def status(reference: UUID, ctx: db.WorkerContext) -> Payout:
    return MockPayoutProvider(*ctx).get_payout_status(reference)
