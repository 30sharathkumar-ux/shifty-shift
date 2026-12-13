import csv
import io
import json
from decimal import Decimal as D

from fastapi import APIRouter, HTTPException
from pydantic import Field

from . import db
from .models import Confirm, Entry, Model, Result

router = APIRouter(prefix="/api")


class Consent(Confirm):
    allowed: bool


@router.post("/consent")
def consent(body: Consent, ctx: db.WorkerContext) -> Result:
    c, w = ctx
    c.execute("update workers set consent=%s where id=%s", (body.allowed, w))
    action = "CSV access granted" if body.allowed else "CSV access revoked"
    db.audit(c, w, action, purpose="import earnings")
    return Result(message=action)


class File(Model):
    csv_text: str = Field(min_length=1, max_length=100000)


class Import(File, Confirm):
    pass


class Preview(Model):
    rows: list[Entry]
    duplicates: int


def parse(text: str) -> list[Entry]:
    if len(text.encode("utf-8")) > 100000:
        raise ValueError()
    reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
    names = reader.fieldnames or []
    if (
        len(names) != len(set(names))
        or not {"day", "source", "amount"} <= set(names)
        or set(names)
        - {
            "day",
            "source",
            "amount",
            "label",
            "tips",
            "bonus",
            "deduction",
            "reference",
            "currency",
            "payout",
        }
    ):
        raise ValueError()
    rows = []
    for row in reader:
        if None in row or None in row.values() or len(rows) >= 250:
            raise ValueError()
        rows.append(
            Entry.model_validate(
                {
                    "kind": "income",
                    "label": "Shift",
                    **{k: v for k, v in row.items() if v.strip()},
                }
            )
        )
    if not rows:
        raise ValueError()
    return rows


def process(body: File, ctx, commit: bool) -> Preview:
    c, w = ctx
    if not c.execute("select consent from workers where id=%s", (w,)).fetchone()[
        "consent"
    ]:
        raise HTTPException(403, "Enable CSV access in Profile first")
    try:
        rows = parse(body.csv_text)
    except (ValueError, csv.Error):
        raise HTTPException(
            422, "Check CSV headers, dates, INR amounts and row limit (250)"
        )
    accepted = []
    with c.transaction(force_rollback=not commit):
        for row in rows:
            data = row.model_dump(mode="json")
            for field in ("amount", "tips", "bonus", "deduction"):
                data[field] = str(getattr(row, field).quantize(D("0.01")))
            if db.save(
                c, w, row, "imported", db.digest(json.dumps(data, sort_keys=True))
            ):
                accepted.append(row)
        if commit:
            db.audit(
                c,
                w,
                f"Imported {len(accepted)} earnings",
                duplicates=len(rows) - len(accepted),
            )
    return Preview(rows=accepted, duplicates=len(rows) - len(accepted))


@router.post("/preview")
def preview(body: File, ctx: db.WorkerContext) -> Preview:
    return process(body, ctx, False)


@router.post("/import")
def upload(body: Import, ctx: db.WorkerContext) -> Preview:
    return process(body, ctx, True)
