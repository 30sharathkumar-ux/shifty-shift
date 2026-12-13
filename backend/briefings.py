import asyncio
import logging
from datetime import date, datetime, timedelta
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from psycopg.types.json import Jsonb

from . import db
from .finance import budget
from .insights import radar
from .models import Confirm, Model, Result, State

router = APIRouter(prefix="/api")
Cadence = Literal["off", "daily", "twice", "weekly"]


class Preferences(Confirm):
    cadence: Cadence


class Brief(Model):
    day: date
    slot: str
    lines: list[str]


class Inbox(Model):
    cadence: Cadence
    items: list[Brief]


def build(s: State, slot: str) -> Brief:
    r = radar(s)
    b = budget(s)
    lines = [
        f"7 days through {s.today} · ₹{r.recent.gross} gross − ₹{r.recent.deductions} fees − ₹{r.recent.work} costs = ₹{r.recent.net} net."
    ]
    if r.alert:
        lines.append(
            f"Daily gross down {abs(r.change):.1f}% · previous 14 days ₹{r.baseline:.2f}, recent 7 days ₹{r.average:.2f}."
        )
    if b.due:
        lines.append(
            "Upcoming · "
            + ", ".join(f"{x.label} ₹{x.amount} on {x.day}" for x in b.due[:4])
        )
    if b.safe is None:
        lines.append(
            "Add available cash and estimated receipts to check the next 7 days."
        )
    else:
        lines.append(
            f"Through {b.end} · ₹{s.plan.cash} + ₹{b.income} estimated − ₹{b.essentials} bills − ₹{s.plan.reserve} reserve = ₹{b.safe}."
        )
        if b.safe < 0:
            lines.append("Possible shortfall. Review the timing of bills and receipts.")
    if r.previous.work and r.recent.work * 4 > r.previous.work * 3:
        lines.append(
            f"Work costs exceed 150% of your prior weekly average of ₹{r.previous.work / 2:.2f}."
        )
    return Brief(day=s.today, slot=slot, lines=lines)


def deliver(c, w, now):
    row = c.execute(
        "select cadence from workers where id=%s for update", (w,)
    ).fetchone()
    if not row:
        return
    mode = row["cadence"]
    if mode == "off" or now.hour < 7 or (mode == "weekly" and now.weekday() != 6):
        return
    slot = (
        "Sunday"
        if mode == "weekly"
        else "Evening"
        if mode == "twice" and now.hour >= 19
        else "Morning"
    )
    if c.execute(
        "select 1 from briefings where worker=%s and day=%s and slot=%s",
        (w, now.date(), slot),
    ).fetchone():
        return
    brief = build(db.state(c, w), slot)
    c.execute(
        "insert into briefings values (%s,%s,%s,%s) on conflict do nothing",
        (w, now.date(), slot, Jsonb(brief.model_dump(mode="json"))),
    )
    c.execute(
        "delete from briefings where worker=%s and day<%s",
        (w, now.date() - timedelta(days=30)),
    )


def tick():
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    with db.connect() as c:
        workers = c.execute("select id from workers where cadence!='off'").fetchall()
        for row in workers:
            with c.transaction():
                deliver(c, row["id"], now)
            c.commit()


async def scheduler():
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception:
            logging.getLogger(__name__).exception("Briefing cycle failed")
        await asyncio.sleep(300)


@router.post("/briefings")
def configure(body: Preferences, ctx: db.WorkerContext) -> Result:
    c, w = ctx
    c.execute("update workers set cadence=%s where id=%s", (body.cadence, w))
    db.audit(c, w, "Briefings · " + body.cadence)
    if body.cadence == "off":
        c.execute("delete from briefings where worker=%s", (w,))
    else:
        deliver(c, w, datetime.now(ZoneInfo("Asia/Kolkata")))
    return Result(message="Briefing settings saved")


@router.get("/briefings")
def inbox(ctx: db.WorkerContext) -> Inbox:
    c, w = ctx
    mode = c.execute("select cadence from workers where id=%s", (w,)).fetchone()[
        "cadence"
    ]
    items = [
        x["content"]
        for x in c.execute(
            "select content from briefings where worker=%s order by day desc,slot limit 5",
            (w,),
        )
    ]
    return Inbox(cadence=mode, items=items)
