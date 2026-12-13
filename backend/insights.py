import os
from datetime import timedelta
from decimal import Decimal as D

from fastapi import APIRouter
from pydantic import Field

from . import db
from .finance import Budget, Due, Totals, budget, totals
from .forecast import Forecast, predict
from .models import Model, Money, State


class Radar(Model):
    previous: Totals
    recent: Totals
    observed: int
    baseline: D | None
    average: D | None
    change: D | None
    difference: D | None
    threshold: int
    alert: bool
    commitments: list[Due]


class Overview(Model):
    forecast: Forecast
    state: State
    radar: Radar
    plan: Budget


class Scenario(Model):
    drop: D = Field(default=D(0), ge=0, le=100, decimal_places=2)
    fixed: Money = D(0)
    extra: Money = D(0)
    days: int = Field(default=0, ge=0, le=7)
    delay: Money = D(0)
    reserve: Money | None = None


class Projection(Model):
    baseline: Budget
    inputs: Scenario
    hypothetical: Budget
    reserve: D


def radar(s: State, threshold: int | None = None) -> Radar:
    if threshold is None:
        threshold = int(os.getenv("DROP_THRESHOLD", "25"))
    recent = totals(s.entries, s.today)
    previous = totals(s.entries, s.today - timedelta(days=7), 14)
    observed = len(
        {
            e.day
            for e in s.entries
            if e.kind == "income" and previous.start <= e.day <= s.today
        }
    )
    baseline = average = change = diff = None
    if observed == 21 and previous.gross > 0:
        baseline = previous.gross / 14
        average = recent.gross / 7
        diff = average - baseline
        change = (2 * recent.gross - previous.gross) * 100 / previous.gross
    return Radar(
        previous=previous,
        recent=recent,
        observed=observed,
        baseline=baseline,
        average=average,
        change=change,
        difference=diff,
        threshold=threshold,
        alert=change is not None and change <= -threshold,
        commitments=budget(s).due,
    )


def simulate(s: State, q: Scenario) -> Projection:
    base = budget(s)
    reserve = s.plan.reserve if q.reserve is None else q.reserve
    income = base.income
    if income is not None:
        income = max(
            D(0), income * (100 - q.drop) / 100 * (7 - q.days) / 7 - q.fixed - q.delay
        )
    essentials = base.essentials + q.extra
    closing = (
        None
        if s.plan.cash is None or income is None
        else s.plan.cash + income - essentials
    )
    result = base.model_copy(
        update={
            "income": income,
            "essentials": essentials,
            "closing": closing,
            "safe": None if closing is None else closing - reserve,
        }
    )
    return Projection(baseline=base, inputs=q, hypothetical=result, reserve=reserve)


router = APIRouter(prefix="/api")


@router.get("/overview")
def overview(ctx: db.WorkerContext) -> Overview:
    s = db.state(*ctx)
    return Overview(
        forecast=predict(s),
        state=s,
        radar=radar(s),
        plan=budget(s),
    )


@router.post("/scenario")
def scenario(body: Scenario, ctx: db.WorkerContext) -> Projection:
    return simulate(db.state(*ctx), body)
