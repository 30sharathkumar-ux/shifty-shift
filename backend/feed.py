"""Read-only synthetic statement adapter. No partner credentials or payouts."""

from datetime import date
from typing import Literal, Protocol

from fastapi import APIRouter, HTTPException

from . import db
from .models import Confirm, Entry, Model, Result

router = APIRouter(prefix="/api/feed")


class Feed(Model):
    enabled: bool
    provider: Literal["Synthetic shift provider"] = "Synthetic shift provider"
    pending: list[Entry]
    revision: str | None = None


class Permission(Confirm):
    enabled: bool


class Accept(Confirm):
    revision: str


class EarningsProvider(Protocol):
    def read(self, day: date) -> list[Entry]: ...


class DemoProvider:
    def read(self, day: date) -> list[Entry]:
        return [
            Entry(
                kind="income",
                source="Demo shifts",
                label="Synthetic shift",
                day=day,
                amount=400,
                bonus=30,
                deduction=20,
                reference=f"sample-{day}",
            )
        ]


def preview(c, w, provider: EarningsProvider) -> Feed:
    enabled = c.execute(
        "select feed_enabled from workers where id=%s", (w,)
    ).fetchone()["feed_enabled"]
    if not enabled:
        return Feed(enabled=False, pending=[])
    s = db.state(c, w)
    seen = {(e.source, e.reference) for e in s.entries if e.reference}
    pending = [
        row for row in provider.read(s.today) if (row.source, row.reference) not in seen
    ]
    revision = (
        db.digest(str(w) + "".join(row.model_dump_json() for row in pending))
        if pending
        else None
    )
    return Feed(enabled=True, pending=pending, revision=revision)


@router.get("")
def read(ctx: db.WorkerContext) -> Feed:
    return preview(*ctx, DemoProvider())


@router.post("/permission")
def permission(body: Permission, ctx: db.WorkerContext) -> Feed:
    c, w = ctx
    c.execute("update workers set feed_enabled=%s where id=%s", (body.enabled, w))
    db.audit(c, w, "Sample feed connected" if body.enabled else "Sample feed revoked")
    return preview(c, w, DemoProvider())


@router.post("/accept")
def accept(body: Accept, ctx: db.WorkerContext) -> Result:
    c, w = ctx
    feed = preview(c, w, DemoProvider())
    if not feed.enabled:
        raise HTTPException(403, "Feed permission revoked")
    if not feed.pending or body.revision != feed.revision:
        raise HTTPException(409, "Preview changed. Reopen Profile to refresh.")
    for e in feed.pending:
        if not c.execute(
            "select 1 from sources where worker=%s and name=%s", (w, e.source)
        ).fetchone():
            db.add_source(c, w, e.source)
        if not db.save(c, w, e, "synthetic"):
            raise HTTPException(409, "Already imported")
    db.audit(c, w, "Sample earnings imported", count=len(feed.pending))
    return Result(message="Sample earnings added")
