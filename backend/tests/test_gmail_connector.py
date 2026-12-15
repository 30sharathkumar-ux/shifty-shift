"""No Gmail traffic leaves this suite. Google endpoints use HTTPX MockTransport."""
from base64 import urlsafe_b64encode
from datetime import timedelta
from hashlib import sha256
import json
import logging
import secrets
from urllib.parse import parse_qs, urlsplit

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.database import get_db
from app.core.security import session_token, start_session
from app.integrations.gmail import SCOPE
from app.main import create_app
from app.models.ledger import DataConnection, FinancialEvidence, GmailOAuthAttempt, IngestionJob
from app.models.tables import AuditEvent, ConsentRecord, Worker, utcnow
from app.services import ingestion

BASE = "/api/v1"
GMAIL = BASE + "/connections/gmail"
COOKIE = "__Secure-shiftshield-gmail"
RAW = "Fuel INR 245.50 on 2026-12-13"
PRIVATE = "OTP 112233 private unrelated text"


class GoogleFixture:
    def __init__(self):
        self.calls = []
        self.challenge = ""
        self.account = "fixture-mailbox@gmail.com"
        self.timeout_revoke = False
        self.rejected_grant = False
        self.expired = False
        self.invalid_access = False
        self.scope = SCOPE

    def handler(self, request):
        path = request.url.path
        params = request.url.params
        form = parse_qs(request.content.decode()) if request.method == "POST" else {}
        self.calls.append((path, dict(params)))
        if path == "/token":
            if form["grant_type"] == ["authorization_code"]:
                verifier = form["code_verifier"][0]
                assert urlsafe_b64encode(sha256(verifier.encode()).digest()).decode().rstrip("=") == self.challenge
                assert form["redirect_uri"] == ["https://api.example.org" + GMAIL + "/callback"]
                return httpx.Response(200, json={
                    "scope": self.scope, "access_token": "first-access", "refresh_token": "fixture-refresh",
                })
            assert form["refresh_token"] == ["fixture-refresh"]
            if self.rejected_grant:
                return httpx.Response(400, json={"error": "invalid_grant"})
            access = "expired-access" if self.invalid_access else "refreshed-access"
            self.invalid_access = False
            return httpx.Response(200, json={"access_token": access})
        if path == "/revoke":
            assert form == {"token": ["fixture-refresh"]}
            return httpx.Response(503 if self.timeout_revoke else 200)
        if path.endswith("/profile"):
            if request.headers["Authorization"] == "Bearer expired-access":
                return httpx.Response(401, json={})
            return httpx.Response(200, json={
                "emailAddress": self.account, "historyId": "210" if self.expired else "100",
            })
        assert request.headers["Authorization"] == "Bearer refreshed-access"
        if path.endswith("/history"):
            assert params["labelId"] == "Label_123"
            assert set(params.get_list("historyTypes")) == {"messageAdded", "labelAdded"}
            if self.expired:
                return httpx.Response(404, json={})
            if "pageToken" not in params:
                assert params["startHistoryId"] == "100"
                return httpx.Response(200, json={
                    "history": [{"messagesAdded": [{"message": {"id": name}} for name in ("eligible", "missed")]}],
                    "historyId": "130", "nextPageToken": "history-next",
                })
            assert params["startHistoryId"] == "100"
            return httpx.Response(200, json={
                "history": [{"labelsAdded": [{"message": {"id": "missed"}}, {"message": {"id": "eligible"}}]}],
                "historyId": "135",
            })
        if path.endswith("/messages"):
            assert params["labelIds"] == "Label_123" and int(params["maxResults"]) == 5
            assert params["q"].startswith("after:")
            if "pageToken" not in params:
                return httpx.Response(200, json={
                    "messages": [{"id": name} for name in ("eligible", "wrong-sender", "wrong-subject", "otp")],
                    "nextPageToken": "backfill-next",
                })
            return httpx.Response(200, json={"messages": [{"id": "eligible"}]})
        name = path.split("/")[-1]
        sender = "other@example.org" if name == "wrong-sender" else "finance@example.org"
        subject = "Private unrelated message" if name == "wrong-subject" else "ShiftShield fixture fuel receipt"
        payload = {"headers": [{"name": "From", "value": sender}, {"name": "Subject", "value": subject}]}
        if params["format"] == "full":
            assert name not in {"wrong-sender", "wrong-subject"}
            raw = (PRIVATE if name == "otp" else RAW).encode()
            payload.update(mimeType="text/plain", body={"size": len(raw), "data": urlsafe_b64encode(raw).decode()})
        return httpx.Response(200, json={"id": name, "labelIds": ["Label_123"], "payload": payload})


@pytest.fixture
def gmail_env(db_session, monkeypatch):
    worker = Worker(external_auth_id="fixture-staging-identity", is_synthetic=False)
    other = Worker(external_auth_id="other-staging-identity", is_synthetic=False)
    db_session.add_all([worker, other])
    db_session.flush()
    settings = Settings(
        _env_file=None, app_env="staging", demo_enabled=False,
        auth_secret_key=secrets.token_urlsafe(40), auth0_issuer="https://identity.example.org/",
        auth0_audience="https://api.example.org", gmail_enabled=True, gmail_provider_approved=True,
        gmail_worker_id=worker.id, gmail_client_id="fictional-client", gmail_client_secret="fictional-secret",
        gmail_token_key=Fernet.generate_key().decode(), gmail_test_account="fixture-mailbox@gmail.com",
        gmail_sender="finance@example.org", gmail_label_id="Label_123",
        gmail_redirect_uri="https://api.example.org" + GMAIL + "/callback",
    )
    sessions = [start_session(db_session, owner, settings, provider_digest=secrets.token_hex(32))
                for owner in (worker, other)]
    db_session.commit()
    headers = [{"Authorization": "Bearer " + session_token(session, settings)} for session in sessions]
    monkeypatch.setattr("app.main.get_settings", lambda: settings)
    fixture = GoogleFixture()
    real_client = httpx.Client
    monkeypatch.setattr(httpx, "Client", lambda **kwargs: real_client(
        transport=httpx.MockTransport(fixture.handler), **kwargs,
    ))
    factory = sessionmaker(bind=db_session.get_bind(), autoflush=False, expire_on_commit=False)
    app = create_app(init_db=False)

    def get_test_db():
        with factory() as db:
            yield db

    app.dependency_overrides[get_db] = get_test_db
    with TestClient(app, base_url="https://api.example.org") as client:
        yield client, headers, settings, fixture, factory


def begin(client, headers, fixture):
    response = client.post(GMAIL + "/authorize", headers=headers)
    assert response.status_code == 200, response.text
    cookie = response.headers["set-cookie"].lower()
    assert all(attribute in cookie for attribute in ("httponly", "secure", "samesite=lax"))
    auth = parse_qs(urlsplit(response.json()["authorization_url"]).query)
    assert auth["scope"] == [SCOPE] and auth["code_challenge_method"] == ["S256"]
    fixture.challenge = auth["code_challenge"][0]
    return {"state": auth["state"][0], "code": "fixture-code"}


def establish(client, headers, fixture):
    callback = begin(client, headers, fixture)
    assert client.get(GMAIL + "/callback", params=callback).status_code == 200
    conn = next(row for row in client.get(BASE + "/connections", headers=headers).json()
                if row["status"] == "active")
    assert conn["provider"] == "gmail" and conn["status"] == "active"
    return conn["id"]


def test_flag_fails_closed(client):
    assert client.get(GMAIL + "/callback", params={"state": "A"*64, "code": "ignored"}).status_code == 400
    with pytest.raises(ValueError, match="provider approval"):
        Settings(_env_file=None, gmail_enabled=True, gmail_provider_approved=False)


def test_oauth_state_account_scope_and_ownership(gmail_env, db_session):
    client, (owner, other), _, fixture, _ = gmail_env
    assert client.get(GMAIL + "/availability", headers=other).json() == {"enabled": False}
    assert client.post(GMAIL + "/authorize", headers=other).status_code == 404
    callback = begin(client, owner, fixture)
    wrong = callback | {"state": "X"*64}
    assert client.get(GMAIL + "/callback", params=wrong).status_code == 400
    assert not fixture.calls
    callback = begin(client, owner, fixture)
    db_session.execute(GmailOAuthAttempt.__table__.update().values(expires_at=utcnow() - timedelta(seconds=1)))
    db_session.commit()
    assert client.get(GMAIL + "/callback", params=callback).status_code == 400
    assert not fixture.calls
    fixture.scope = SCOPE + " https://mail.google.com/"
    assert client.get(GMAIL + "/callback", params=begin(client, owner, fixture)).status_code == 403
    fixture.scope = SCOPE
    fixture.account = "wrong-mailbox@gmail.com"
    assert client.get(GMAIL + "/callback", params=begin(client, owner, fixture)).status_code == 403
    assert not client.get(BASE + "/connections", headers=owner).json()
    fixture.account = "fixture-mailbox@gmail.com"
    params = begin(client, owner, fixture)
    cookie = client.cookies.get(COOKIE)
    client.cookies.clear()
    assert client.get(GMAIL + "/callback", params=params).status_code == 400
    client.cookies.set(COOKIE, cookie, domain="api.example.org")
    assert client.get(GMAIL + "/callback", params=params).status_code == 200
    client.cookies.set(COOKIE, cookie, domain="api.example.org")
    assert client.get(GMAIL + "/callback", params=params).status_code == 400
    connection = db_session.scalar(select(DataConnection))
    assert b"fixture-refresh" not in connection.encrypted_credential_ref
    assert client.get(f"{BASE}/connections/{connection.id}/health", headers=other).status_code == 404


def sync(client, owner, connection, settings, factory, key):
    response = client.post(f"{BASE}/connections/{connection}/sync", headers=owner | {"Idempotency-Key": key})
    assert response.status_code == 202, response.text
    assert ingestion.run_one(factory, settings)
    return client.get(f"{BASE}/inbox/jobs/{response.json()['id']}", headers=owner).json()


def test_backfill_history_duplicates_expiration_and_privacy(gmail_env, db_session, caplog):
    client, (owner, _), settings, fixture, factory = gmail_env
    caplog.set_level(logging.DEBUG)
    # TestClient logs the callback URL as an outbound request. Uvicorn redacts it.
    caplog.set_level(logging.WARNING, logger="httpx2")
    connection = establish(client, owner, fixture)
    fixture.invalid_access = True
    for page in range(4):
        assert sync(client, owner, connection, settings, factory, f"page-{page}")["status"] == "succeeded"
    assert any(params.get("pageToken") == "backfill-next" for _, params in fixture.calls)
    assert any(params.get("pageToken") == "history-next" for _, params in fixture.calls)
    candidates = client.get(BASE + "/inbox/candidates", headers=owner).json()
    assert len(candidates) == 2 and all(row["amount"] == "245.50" for row in candidates)
    assert {e.external_id for e in db_session.scalars(select(FinancialEvidence))} == {
        "gmail:" + sha256(f"{fixture.account}:{name}".encode()).hexdigest()
        for name in ("eligible", "missed")
    }
    review = client.post(BASE + "/inbox/candidates/" + candidates[0]["id"] + "/review",
                         headers=owner, json={"decision": "confirm", "version": 1})
    assert review.status_code == 200 and review.json()["review_state"] == "confirmed"
    assert all(j.payload == {} for j in db_session.scalars(select(IngestionJob)))
    assert all(RAW not in json.dumps(e.event_metadata) for e in db_session.scalars(select(AuditEvent)))
    assert all(value not in caplog.text for value in (RAW, PRIVATE, "fixture-refresh", "fixture-code", "wrong-subject"))
    fixture.expired = True
    for page in range(2):
        assert sync(client, owner, connection, settings, factory, f"recover-{page}")["status"] == "succeeded"
    assert len(client.get(BASE + "/inbox/candidates", headers=owner).json()) == 2
    fixture.rejected_grant = True
    assert sync(client, owner, connection, settings, factory, "expired")["error_category"] == "gmail_grant_expired"
    fixture.rejected_grant = False
    assert client.post(f"{BASE}/connections/{connection}/revoke", headers=owner).is_success
    replacement = establish(client, owner, fixture)
    assert replacement != connection
    assert sync(client, owner, replacement, settings, factory, "reauthorized")["status"] == "succeeded"
    assert len(client.get(BASE + "/inbox/candidates", headers=owner).json()) == 2


@pytest.mark.parametrize("via_consent", [False, True])
def test_disconnect_cancels_job_and_retries_provider_revocation(gmail_env, db_session, via_consent):
    client, (owner, _), settings, fixture, factory = gmail_env
    connection = establish(client, owner, fixture)
    path = f"{BASE}/connections/{connection}"
    queued = client.post(path + "/sync", headers=owner | {"Idempotency-Key": "queued"}).json()
    fixture.timeout_revoke = True
    target = path if not via_consent else f"{BASE}/consent/{db_session.scalar(select(ConsentRecord.id))}"
    assert client.post(target + "/revoke", headers=owner).status_code == 503
    assert client.get(path + "/health", headers=owner).json()["revocation_pending"]
    assert client.get(f"{BASE}/inbox/jobs/{queued['id']}", headers=owner).json()["status"] == "cancelled"
    assert client.post(path + "/sync", headers=owner | {"Idempotency-Key": "new"}).status_code == 409
    assert not ingestion.run_one(factory, settings)
    fixture.timeout_revoke = False
    assert client.post(target + "/revoke", headers=owner).json().get("status", "revoked") == "revoked"
    health = client.get(path + "/health", headers=owner).json()
    assert health["status"] == "revoked" and not health["revocation_pending"]
    db_session.expire_all()
    assert db_session.scalar(select(DataConnection)).encrypted_credential_ref is None
