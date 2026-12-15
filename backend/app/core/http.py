"""Shared HTTP boundaries. Error responses use only server-owned text."""

from collections import OrderedDict
import csv
from decimal import DecimalException
import json
import logging
import time
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.exc import DataError, IntegrityError
from starlette.exceptions import HTTPException

from app.core.config import Settings
from app.core.security import InvalidCredentials
from app.integrations.auth0 import IdentityUnavailable
from app.services.financial_engine import FinancialCalculationError

logger = logging.getLogger("shiftshield.http")

MESSAGES = {
    400: "Malformed request",
    401: "Invalid or expired credentials",
    403: "Access denied",
    404: "Resource not found",
    405: "Method not allowed",
    409: "Record already exists or conflicts with existing data",
    413: "Request too large",
    415: "Unsupported media type",
    422: "Invalid request data",
    429: "Too many requests",
    500: "Internal server error",
    503: "Service temporarily unavailable",
}


class AccessLogFilter(logging.Filter):
    """Uvicorn normally logs the raw request target, including the query."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.args, tuple) and len(record.args) == 5:
            client, method, _, version, status = record.args
            record.args = (client, method, "[redacted]", version, status)
        return True


class RequestLimits:
    """Bounded per-process counters, updated synchronously on the ASGI event loop."""

    def __init__(self) -> None:
        self.windows: OrderedDict[tuple[str, str], tuple[int, int]] = OrderedDict()

    def retry_after(self, host: str, group: str, limit: int) -> int:
        now = int(time.monotonic())
        key = (host, group)
        end, count = self.windows.get(key, (0, 0))
        if now >= end:
            end, count = now + 60, 0
        self.windows[key] = end, count + 1
        self.windows.move_to_end(key)
        if len(self.windows) > 10000:
            self.windows.popitem(last=False)
        return end - now if count >= limit else 0


def error(request: Request, status: int, headers: dict | None = None) -> JSONResponse:
    detail = MESSAGES.get(status, "Request failed")
    if status == 503 and request.app.state.settings.local:
        if request.url.path.endswith("/voice/audio"):
            detail = "Speech unavailable. Check SARVAM_API_KEY or OPENAI_API_KEY, or use text."
        elif request.url.path.endswith("/extract/document"):
            detail = "Image extraction unavailable. Check GEMINI_API_KEY or OPENAI_API_KEY."
    return JSONResponse(
        {"detail": detail, "request_id": request.state.request_id},
        status_code=status, headers=headers,
    )


async def reject_worker_selector(request: Request) -> None:
    """The API derives ownership from authentication, never a caller's worker_id."""
    if "worker_id" in request.query_params:
        raise HTTPException(422)
    if request.method not in {"POST", "PATCH", "PUT"}:
        return
    media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    if media_type in {"multipart/form-data", "application/x-www-form-urlencoded"}:
        if "worker_id" in await request.form():
            raise HTTPException(422)
    elif not media_type or media_type == "application/json" or media_type.endswith("+json"):
        # FastAPI has already parsed and cached the body for typed endpoints.
        if not await request.body():
            return
        try:
            body = await request.json()
        except (json.JSONDecodeError, UnicodeError, RecursionError) as exc:
            raise HTTPException(400) from exc
        if isinstance(body, dict) and "worker_id" in body:
            raise HTTPException(422)


def install_http_controls(app: FastAPI, settings: Settings) -> None:
    access = logging.getLogger("uvicorn.access")
    if not any(isinstance(item, AccessLogFilter) for item in access.filters):
        access.addFilter(AccessLogFilter())

    limits = RequestLimits()
    prefix = settings.api_prefix
    login_paths = {prefix + path for path in (
        "/auth/session", "/demo/profiles", "/demo/profiles/seed", "/workers"
    )}

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error(request, exc.status_code, exc.headers)

    @app.exception_handler(InvalidCredentials)
    async def unauthorized(request: Request, exc: InvalidCredentials):
        return error(request, 401, {"WWW-Authenticate": "Bearer"})

    @app.exception_handler(IdentityUnavailable)
    async def unavailable(request: Request, exc: IdentityUnavailable):
        return error(request, 503)

    @app.exception_handler(IntegrityError)
    async def conflict(request: Request, exc: IntegrityError):
        return error(request, 409)

    async def invalid_input(request: Request, exc: Exception):
        return error(request, 422)

    for kind in (
        RequestValidationError, ValidationError, DataError, FinancialCalculationError,
        DecimalException, csv.Error, UnicodeError, OverflowError,
    ):
        app.add_exception_handler(kind, invalid_input)

    @app.middleware("http")
    async def protect(request: Request, call_next):
        request.state.request_id = uuid4().hex
        host = request.client.host if request.client else "unknown"
        retry = limits.retry_after(host, "api", settings.requests_per_minute)
        if not retry and request.scope["path"].rstrip("/") in login_paths:
            retry = limits.retry_after(host, "login", settings.login_requests_per_minute)
        length = request.headers.get("content-length", "0")
        if retry:
            response = error(request, 429, {"Retry-After": str(retry)})
        elif not length.isascii() or not length.isdigit():
            response = error(request, 400)
        elif len(length) > 10 or int(length) > 12 * 1024 * 1024:
            response = error(request, 413)
        elif request.method == "POST" and request.url.path.rstrip("/") in {
            prefix + path for path in ("/extract/document", "/bank/statements/preview", "/bank/statements/queue")
        } and (
            "content-length" not in request.headers or "transfer-encoding" in request.headers
            or int(length) > 4 * 1024 * 1024 + 65536
        ):
            response = error(request, 413)
        elif request.method == "POST" and request.url.path.rstrip("/") == prefix + "/inbox/jobs" and (
            "content-length" not in request.headers or "transfer-encoding" in request.headers
            or int(length) > 320 * 1024
        ):
            response = error(request, 413)
        else:
            try:
                response = await call_next(request)
            except Exception as exc:
                # Do not log exception strings, headers, request data or raw URLs.
                logger.error("request_id=%s error=%s", request.state.request_id, type(exc).__name__)
                response = error(request, 500)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["Cache-Control"] = "no-store"
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.gmail_enabled,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID", "Idempotency-Key"],
        expose_headers=["X-Request-ID", "Retry-After"],
    )
