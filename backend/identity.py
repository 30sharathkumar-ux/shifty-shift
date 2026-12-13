import json
import os
import secrets
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi import APIRouter, HTTPException
from pydantic import SecretStr

from . import db
from .models import Confirm, Model, Result, Session

router = APIRouter(prefix="/api")


def cipher():
    key = os.getenv("SHIFT_PROFILE_KEY")
    if key:
        return Fernet(key.encode())
    if os.getenv("DATABASE_URL"):
        raise RuntimeError("Set SHIFT_PROFILE_KEY for external databases")
    directory = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "ShiftShieldDemo"
    directory.mkdir(exist_ok=True)
    path = directory / "profiles.key"
    if not path.exists():
        with path.open("xb") as f:
            f.write(Fernet.generate_key())
    return Fernet(path.read_bytes())


def seal(profile: dict) -> dict:
    return {"sealed": cipher().encrypt(json.dumps(profile).encode()).decode()}


def unseal(profile: dict) -> dict:
    return (
        json.loads(cipher().decrypt(profile["sealed"].encode()))
        if "sealed" in profile
        else profile
    )


class Recovery(Model):
    code: str


class Redeem(Confirm):
    code: SecretStr


@router.post("/recovery")
def issue(body: Confirm, ctx: db.WorkerContext) -> Recovery:
    c, w = ctx
    code = secrets.token_urlsafe(32)
    c.execute("update workers set recovery_hash=%s where id=%s", (db.digest(code), w))
    db.audit(c, w, "Recovery code issued")
    return Recovery(code=code)


@router.post("/recover")
def recover(body: Redeem) -> Session:
    token = secrets.token_urlsafe(32)
    with db.connect() as c:
        row = c.execute(
            "update workers set recovery_hash=null,token_hash=%s,expires_at=now()+interval '7 days' where recovery_hash=%s returning id",
            (db.digest(token), db.digest(body.code.get_secret_value().strip())),
        ).fetchone()
        if not row:
            raise HTTPException(401, "Invalid or used code")
        db.audit(c, row["id"], "Session recovered")
    return Session(token=token)


@router.post("/logout")
def logout(body: Confirm, ctx: db.WorkerContext) -> Result:
    c, w = ctx
    if not c.execute(
        "select 1 from workers where id=%s and recovery_hash is not null", (w,)
    ).fetchone():
        raise HTTPException(409, "Create and keep a recovery code before signing out.")
    c.execute("update workers set expires_at=now() where id=%s", (w,))
    db.audit(c, w, "Signed out")
    return Result(message="Signed out")
