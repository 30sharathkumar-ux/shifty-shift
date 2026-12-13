import base64
import hashlib
import io
import json
import re
import subprocess
from datetime import date
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import APIRouter, HTTPException
from PIL import Image, ImageOps
from pydantic import Field

from . import db
from .copilot import Draft
from .models import Confirm, Model

router = APIRouter(prefix="/api")
slots = BoundedSemaphore(1)


class Scan(Confirm):
    image: str = Field(max_length=2800000, min_length=4)


class Receipt(Model):
    draft: Draft
    confidence: int
    fingerprint: str
    duplicate: bool


def parse(text: str, sources: list[str]) -> Draft:
    text = text.lower()
    if re.search(r"\b(usd|eur|gbp)\b|[$€£]", text):
        raise ValueError()
    amounts = re.findall(
        r"(?mi)^\s*(?:grand total|total(?: earnings)?|earnings|amount paid|payout)\s*[:=]?\s*(?:inr|rs\.?|₹)?\s*([\d,]+(?:\.\d{1,2})?)\s*$",
        text,
    )
    dates = re.findall(r"\b\d{4}-\d\d-\d\d\b", text)
    names = [s for s in sources if s.lower() in text]
    income = bool(re.search("earnings|payout", text))
    category = next(
        (
            name
            for key, name in [
                ("petrol|fuel|diesel", "Fuel"),
                ("food|restaurant", "Food"),
                ("repair", "Repairs"),
            ]
            if re.search(key, text)
        ),
        None,
    )
    return Draft(
        kind="income" if income else "household" if category == "Food" else "work",
        amount=amounts[0].replace(",", "") if len(amounts) == 1 else None,
        day=date.fromisoformat(dates[0]) if len(dates) == 1 else None,
        label="Shift" if income else category,
        source=names[0] if income and len(names) == 1 else None,
    )


@router.post("/ocr")
def recognize(body: Scan, ctx: db.WorkerContext) -> Receipt:
    if not slots.acquire(False):
        raise HTTPException(429, "Scanner busy. Try again shortly.")
    try:
        image = base64.b64decode(body.image, validate=True)
        with Image.open(io.BytesIO(image), formats=["PNG", "JPEG"]) as im:
            if im.width * im.height > 6000000:
                raise ValueError()
            pixels = ImageOps.exif_transpose(im).convert("L")
            pixels.thumbnail((1800, 1800))
            buf = io.BytesIO()
            pixels.save(buf, "PNG")
        fingerprint = hashlib.sha256(buf.getvalue()).hexdigest()
        p = subprocess.run(
            ["node", str(Path(__file__).with_name("read.cjs"))],
            input=buf.getvalue(),
            capture_output=True,
            timeout=25,
            check=True,
        )

        data = json.loads(p.stdout)
        draft = parse(data["text"], db.state(*ctx).profile.sources)
        c, w = ctx
        duplicate = bool(
            c.execute(
                "select 1 from ledger where worker=%s and fingerprint=%s",
                (w, fingerprint),
            ).fetchone()
        )
        return Receipt(
            draft=draft,
            confidence=data["confidence"],
            fingerprint=fingerprint,
            duplicate=duplicate,
        )
    except (
        ValueError,
        OSError,
        Image.DecompressionBombError,
        subprocess.SubprocessError,
    ):
        raise HTTPException(
            422,
            "Cannot read this image. Try a clear INR PNG or JPEG up to 6 megapixels.",
        )
    finally:
        slots.release()
