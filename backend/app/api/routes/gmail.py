"""OAuth browser handoff for the approved Gmail fixture mailbox."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from app.api.deps import get_current_session, get_current_worker
from app.core.database import get_db
from app.services import gmail_oauth

router = APIRouter(prefix="/connections/gmail", tags=["gmail"])


class GmailStart(BaseModel):
    authorization_url: str


@router.get("/availability")
def availability(request: Request, worker=Depends(get_current_worker)) -> dict[str, bool]:
    return {"enabled": request.app.state.settings.gmail_allowed(worker.id)}


@router.post("/authorize", response_model=GmailStart)
def authorize(request: Request, response: Response, worker=Depends(get_current_worker),
              session=Depends(get_current_session), db=Depends(get_db)):
    url, browser = gmail_oauth.begin(db, request.app.state.settings, worker, session)
    response.set_cookie(gmail_oauth.COOKIE, browser, max_age=gmail_oauth.LIFETIME,
                        secure=True, httponly=True, samesite="lax",
                        path=request.app.state.settings.api_prefix + "/connections/gmail/callback")
    return GmailStart(authorization_url=url)


@router.get("/callback", include_in_schema=False, response_class=HTMLResponse)
def callback(
    request: Request, state: Annotated[str, Query(pattern=r"^[A-Za-z0-9_-]{64}$")],
    code: Annotated[str | None, Query(max_length=4096)] = None, db=Depends(get_db),
):
    settings = request.app.state.settings
    browser = request.cookies.get(gmail_oauth.COOKIE, "")
    if not settings.gmail_enabled or len(browser) != 64:
        raise HTTPException(400)
    status = 200
    message = "Gmail connected. Return to ShiftShield and refresh the inbox."
    try:
        gmail_oauth.complete(db, settings, state, browser, code)
    except HTTPException as exc:
        status = exc.status_code
        message = "Gmail authorization could not be completed. Return to ShiftShield and start a new authorization."
    response = HTMLResponse(
        "<!doctype html><meta charset=utf-8><title>ShiftShield Gmail</title><p>" + message + "</p>",
        status_code=status, headers={"Referrer-Policy": "no-referrer", "Content-Security-Policy": "default-src 'none'"},
    )
    response.delete_cookie(gmail_oauth.COOKIE, path=settings.api_prefix + "/connections/gmail/callback",
                           secure=True, httponly=True, samesite="lax")
    return response
