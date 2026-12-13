import hashlib
import os
import secrets
from pathlib import Path
from typing import Annotated
from uuid import UUID

import psycopg
from fastapi import Depends, Header, HTTPException
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from .models import Entry, State, today


def connect():
    url = os.getenv("DATABASE_URL")
    if not url:
        secret = (
            Path(os.environ.get("LOCALAPPDATA", Path.home()))
            / "ShiftShieldDemo"
            / "password"
        ).read_text()
        url = f"postgresql://shield:{secret}@127.0.0.1:55439/postgres"
    return psycopg.connect(url, row_factory=dict_row)


def digest(value: str):
    return hashlib.sha256(value.encode()).hexdigest()


def audit(c, w, action, **data):
    c.execute(
        "insert into events(worker,action,details) values(%s,%s,%s)",
        (w, action, Jsonb(data)),
    )


def auth(authorization: str = Header("")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Sign in again")
    with connect() as c:
        row = c.execute(
            "select id from workers where token_hash=%s and expires_at>now() for update",
            (digest(authorization[7:]),),
        ).fetchone()
        if not row:
            raise HTTPException(401, "Invalid session")
        yield c, row["id"]


def create(c, p):
    from .identity import seal

    token = secrets.token_urlsafe(32)
    w = c.execute(
        "insert into workers(token_hash,profile) values(%s,%s) returning id",
        (digest(token), Jsonb(seal(p.model_dump(exclude={"sources"})))),
    ).fetchone()["id"]
    for name in set(p.sources):
        add_source(c, w, name)
    return token, w


def add_source(c, w, name):
    if (
        c.execute("select count(*) as n from sources where worker=%s", (w,)).fetchone()[
            "n"
        ]
        >= 20
    ):
        raise HTTPException(422, "This demo supports up to 20 sources")
    c.execute(
        "insert into sources(worker,name) values(%s,%s) on conflict do nothing",
        (w, name),
    )


def save(c, w, e: Entry, origin="manual", fingerprint=None):
    if (
        e.source
        and not c.execute(
            "select 1 from sources where worker=%s and name=%s", (w, e.source)
        ).fetchone()
    ):
        raise HTTPException(422, "Add the income source first")
    if e.reference and e.source and origin != "ocr":
        fingerprint = digest(repr((e.source, e.reference)))
    data = e.model_dump()
    fields = ",".join(data)
    return c.execute(
        f"insert into ledger(worker,origin,fingerprint,{fields}) values(%s,%s,%s,{','.join(['%s'] * len(data))}) on conflict do nothing",
        (w, origin, fingerprint, *data.values()),
    ).rowcount


def state(c, w) -> State:
    row = c.execute(
        "select profile,cash,expected,reserve,consent from workers where id=%s", (w,)
    ).fetchone()
    from .identity import unseal

    profile = unseal(row.pop("profile"))
    profile["sources"] = [
        s["name"]
        for s in c.execute(
            "select name from sources where worker=%s order by name", (w,)
        )
    ]
    entries = c.execute(
        "select * from ledger where worker=%s order by day desc,created_at desc,id",
        (w,),
    ).fetchall()
    for e in entries:
        for key in ("worker", "fingerprint", "created_at"):
            del e[key]
    history = c.execute(
        "select action,created_at from events where worker=%s order by created_at desc limit 20",
        (w,),
    ).fetchall()
    return State(
        profile=profile,
        entries=entries,
        audit=history,
        consent=row.pop("consent"),
        plan=row,
        today=today(),
    )


WorkerContext = Annotated[tuple[psycopg.Connection, UUID], Depends(auth)]
