"""Authenticated preview, consent and intake for Phase 07 fixtures."""

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from app.api.routes.extract import pdf_text
from app.api.routes.ledger import Database, FixtureWorker, RequestKey, connection_view
from app.models.ledger import DataConnection
from app.models.tables import ConsentRecord
from app.schemas.bank import BankChannel, BankConsentRequest, StatementCommit, StatementPreview
from app.schemas.jobs import JobOut
from app.schemas.ledger import ConnectionOut
from app.services import bank_consent, bank_statements, inbox
from app.services.ingestion import enqueue

router = APIRouter(prefix="/bank", tags=["synthetic-bank"])
MAX_FILE = 4 * 1024 * 1024


class BankAccess(BaseModel):
    connection: ConnectionOut
    consent_status: Literal["pending", "granted", "expired", "revoked"]
    date_range: BankConsentRequest
    availability: Literal["not_requested", "partial", "complete"]


def access(db, worker, row):
    consent = inbox.owned(db, worker, ConsentRecord, row.consent_id)
    connection = connection_view(row)
    status = connection.status if connection.status in {"expired", "revoked"} else consent.consent_status
    return BankAccess(
        connection=connection, consent_status=status, date_range=bank_consent.consent_range(consent),
        availability=row.cursor if row.cursor in {"partial", "complete"} else "not_requested",
    )


@router.get("/connections/{channel}")
def current_access(channel: BankChannel, worker: FixtureWorker, db: Database) -> BankAccess | None:
    row = bank_consent.latest_connection(db, worker, channel)
    return access(db, worker, row) if row else None


@router.post("/connections/{channel}")
def begin(channel: BankChannel, period: BankConsentRequest, worker: FixtureWorker, db: Database) -> BankAccess:
    with inbox.mutation(db):
        row = bank_consent.begin(db, worker, channel, period)
    return access(db, worker, row)


@router.post("/mock-consents/{connection_id}/approve")
def approve(connection_id: UUID, worker: FixtureWorker, db: Database) -> BankAccess:
    with inbox.mutation(db):
        row = bank_consent.approve(db, worker, connection_id)
    return access(db, worker, row)


async def statement(file: UploadFile) -> StatementPreview:
    try:
        content_type = (file.content_type or "").lower()
        if content_type not in {"text/csv", "application/csv", "application/pdf", "application/vnd.ms-excel"}:
            raise HTTPException(400)
        data = await file.read(MAX_FILE + 1)
    finally:
        await file.close()
    if len(data) > MAX_FILE or (content_type != "application/pdf" and len(data) > bank_statements.MAX_TEXT_BYTES):
        raise HTTPException(413)
    if content_type == "application/pdf":
        text = await run_in_threadpool(pdf_text, data)
    else:
        try:
            text = data.decode("utf-8-sig")
        except UnicodeError:
            raise bank_statements.StatementError("Use a UTF-8 CSV or a text PDF.") from None
    return bank_statements.preview(text)


def invalid_statement(request: Request, exc: ValueError):
    # Only controlled parser messages, never original document fragments.
    return JSONResponse({"detail": str(exc), "request_id": request.state.request_id}, status_code=422)


@router.post("/statements/preview", response_model=StatementPreview)
async def preview_statement(request: Request, worker: FixtureWorker, file: UploadFile = File()) -> StatementPreview:
    try:
        return await statement(file)
    except bank_statements.StatementError as exc:
        return invalid_statement(request, exc)


@router.post("/statements/queue", status_code=202, response_model=JobOut)
async def queue_statement(
    request: Request, worker: FixtureWorker, db: Database, key: RequestKey,
    connection_id: UUID = Form(), fingerprint: str = Form(pattern=r"^[0-9a-f]{64}$"),
    file: UploadFile = File(),
) -> JobOut:
    # Check ownership before parsing. Enqueue and its runner recheck the
    # connection under lock, since consent may change while parsing.
    connection = inbox.owned(db, worker, DataConnection, connection_id)
    if connection.provider != "bank_statement" or access(db, worker, connection).consent_status != "granted":
        raise HTTPException(409)
    try:
        document = await statement(file)
    except bank_statements.StatementError as exc:
        return invalid_statement(request, exc)
    if document.fingerprint != fingerprint:
        raise HTTPException(409)
    if document.issues:
        return invalid_statement(request, ValueError(document.issues[0]))
    period = bank_consent.consent_range(inbox.owned(db, worker, ConsentRecord, connection.consent_id))
    if any(not period.from_date <= row.transaction_date <= period.to_date for row in document.rows):
        return invalid_statement(request, ValueError("Transaction dates fall outside the consent period."))
    events = [
        bank_statements.bank_event(connection_id, row, document.masked_account, document.account_key, "uploaded_statement")
        for row in document.rows
    ]
    payload = StatementCommit(connection_id=connection_id, fingerprint=fingerprint)
    with inbox.mutation(db):
        job = enqueue(db, worker, connection_id, payload, key, provider="bank_statement", events=events)
    return JobOut.model_validate(job)
