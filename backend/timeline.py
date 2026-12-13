from datetime import date, timedelta
from decimal import Decimal as D

from fastapi import APIRouter, HTTPException
from pydantic import Field

from . import db
from .finance import due_on
from .insights import Scenario
from .models import Model, State

router = APIRouter(prefix="/api")


class Experiment(Scenario):
    payout_shift: int = Field(default=0, ge=0, le=30)
    extra_on: int = Field(default=1, ge=1, le=30)


class Point(Model):
    day: date
    bills: list[str]
    due: D
    receipt: D
    baseline: D
    available: D


class Timeline(Model):
    points: list[Point]
    first_gap: date | None
    minimum: D
    reserve: D


def timeline(s: State, q: Experiment) -> Timeline:
    p = s.plan
    if p.cash is None or p.expected is None:
        raise HTTPException(422, "Save cash and estimated weekly income in Plan first")
    reserve = p.reserve if q.reserve is None else q.reserve

    # Work in seven-day blocks. Compute cumulative receipts directly to avoid drift.
    def accrued(days: int) -> D:
        if days <= 0:
            return D(0)
        shifts = days - (days // 7) * q.days - min(days % 7, q.days)
        return max(D(0), p.expected * (100 - q.drop) * shifts / 700 - q.fixed - q.delay)

    points = []
    cost = D(0)
    for i in range(1, 31):
        day = s.today + timedelta(days=i - 1)
        bills = [e for e in s.entries if e.kind == "bill" and due_on(e, day)]
        due = sum((e.amount for e in bills), D(0))
        cost += due
        n = i - q.payout_shift
        points.append(
            Point(
                day=day,
                bills=[e.label for e in bills],
                due=due,
                receipt=accrued(n) - accrued(n - 1),
                baseline=p.cash + p.expected * i / 7 - cost - p.reserve,
                available=p.cash
                + accrued(n)
                - cost
                - reserve
                - (q.extra if i >= q.extra_on else 0),
            )
        )
    return Timeline(
        points=points,
        first_gap=next((x.day for x in points if x.available < 0), None),
        minimum=min(x.available for x in points),
        reserve=reserve,
    )


@router.post("/timeline")
def run(body: Experiment, ctx: db.WorkerContext) -> Timeline:
    return timeline(db.state(*ctx), body)
