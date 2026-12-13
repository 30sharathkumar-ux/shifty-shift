from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal as D

from .models import Entry, Model, State


class Totals(Model):
    start: date
    end: date
    gross: D
    deductions: D
    work: D
    household: D
    net: D
    sources: dict[str, D]
    daily: dict[date, D]


def totals(entries: list[Entry], end: date, days: int = 7) -> Totals:
    daily = {end - timedelta(days=i): D(0) for i in reversed(range(days))}
    sources = {}
    deductions = work = household = D(0)
    for e in entries:
        if e.day not in daily:
            continue
        if e.kind == "income":
            gross = e.amount + e.bonus + e.tips
            sources[e.source] = sources.get(e.source, D(0)) + gross
            daily[e.day] += gross
            deductions += e.deduction
        if e.kind == "work":
            work += e.amount
        if e.kind == "household":
            household += e.amount
    gross = sum(daily.values(), D(0))
    return Totals(
        start=min(daily),
        end=end,
        gross=gross,
        deductions=deductions,
        work=work,
        household=household,
        net=gross - deductions - work,
        sources=sources,
        daily=daily,
    )


class Due(Model):
    label: str
    day: date
    amount: D


class Budget(Model):
    start: date
    end: date
    due: list[Due]
    essentials: D
    income: D | None
    closing: D | None
    safe: D | None


def due_on(e: Entry, d: date) -> bool:
    if d < e.day:
        return False
    if e.frequency == "weekly":
        return (d - e.day).days % 7 == 0
    if e.frequency == "monthly":
        return d.day == min(e.day.day, monthrange(d.year, d.month)[1])
    return d == e.day


def budget(s: State) -> Budget:
    dates = [s.today + timedelta(days=i) for i in range(7)]
    bills = [
        Due(day=d, amount=e.amount, label=e.label)
        for d in dates
        for e in s.entries
        if e.kind == "bill" and due_on(e, d)
    ]
    essential = sum((b.amount for b in bills), D(0))
    p = s.plan
    closing = (
        None
        if p.cash is None or p.expected is None
        else p.cash + p.expected - essential
    )
    return Budget(
        start=dates[0],
        end=dates[-1],
        due=bills,
        essentials=essential,
        income=p.expected,
        closing=closing,
        safe=None if closing is None else closing - p.reserve,
    )
