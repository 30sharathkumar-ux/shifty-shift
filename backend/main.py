import asyncio
import contextlib
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path
from time import monotonic

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from . import (
    briefings,
    copilot,
    db,
    feed,
    identity,
    imports,
    insights,
    ocr,
    safety,
    sample,
    timeline,
)
from .models import Confirm, Result, Save, Session, Signup, Source, State, Update


@asynccontextmanager
async def lifespan(app):
    identity.cipher()
    with db.connect() as c:
        for migration in sorted(Path(__file__).parent.glob("[0-9]*.sql")):
            c.execute(migration.read_text())
    task = asyncio.create_task(briefings.scheduler())
    try:
        yield
    finally:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        f"http://{host}:{port}"
        for host in ("localhost", "127.0.0.1")
        for port in (8000, 8081)
    ],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
hits = defaultdict(deque)


@app.middleware("http")
async def limits(request, call_next):
    if request.method == "POST":
        if not request.headers.get("content-length", "").isdigit() or int(
            request.headers["content-length"]
        ) > (2810000 if request.url.path == "/api/ocr" else 300000):
            return JSONResponse({"detail": "Request too large"}, 413)
        q = hits[request.client.host]
        now = monotonic()
        while q and q[0] < now - 60:
            q.popleft()
        if len(q) >= 180:
            return JSONResponse({"detail": "Try again in a minute"}, 429)
        q.append(now)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


@app.post("/api/signup")
def signup(body: Signup) -> Session:
    with db.connect() as c:
        token, w = db.create(c, body.profile or sample.profile(body.demo))
        if body.demo:
            sample.seed(c, w, body.demo)
        db.audit(c, w, "Profile created")
        return Session(token=token)


@app.get("/api/state")
def dashboard(ctx: db.WorkerContext) -> State:
    return db.state(*ctx)


@app.post("/api/source")
def source(body: Source, ctx: db.WorkerContext) -> Result:
    db.add_source(*ctx, body.name)
    db.audit(*ctx, "Source added")
    return Result(message="Source ready")


@app.post("/api/entry")
def entry(body: Save, ctx: db.WorkerContext) -> Result:
    if not db.save(*ctx, body.entry, "ocr" if body.scan else "manual", body.scan):
        raise HTTPException(409, "Duplicate reference")
    db.audit(*ctx, "Recorded " + body.entry.kind)
    return Result(message="Entry saved")


@app.post("/api/plan")
def plan(body: Update, ctx: db.WorkerContext) -> Result:
    c, w = ctx
    c.execute(
        "update workers set cash=%s,expected=%s,reserve=%s,updated_at=now() where id=%s",
        (body.cash, body.expected, body.reserve, w),
    )
    db.audit(c, w, "Plan updated")
    return Result(message="Plan saved")


@app.post("/api/delete")
def delete(body: Confirm, ctx: db.WorkerContext) -> Result:
    c, w = ctx
    c.execute("delete from workers where id=%s", (w,))
    return Result(message="Profile deleted")


for module in [
    feed,
    identity,
    timeline,
    briefings,
    imports,
    insights,
    copilot,
    safety,
    ocr,
]:
    app.include_router(module.router)
web = Path(__file__).resolve().parents[1] / "mobile" / "dist"
if web.exists():
    app.mount("/", StaticFiles(directory=web, html=True))
