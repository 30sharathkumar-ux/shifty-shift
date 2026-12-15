"""Phase 01 regression coverage. All identities and keys are local fixtures."""

import secrets
import time
import uuid

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import jwt
from pydantic import ValidationError
import pytest
from sqlalchemy import select

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.main import create_app
from app.models.tables import Worker, WorkerSession
from app.services.audit import redact_metadata

API = "/api/v1"
ISSUER = "https://tenant.example.org/"
AUDIENCE = "https://api.example.org/shiftshield"


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def local_worker(client, label):
    response = client.post(API + "/workers", json={"external_auth_id": label})
    assert response.status_code == 201
    assert response.json()["worker"]["is_synthetic"]
    return bearer(response.json()["access_token"])


@pytest.mark.parametrize("override", [
    {"auth_secret_key": ""},
    {"auth_secret_key": "dev-only-change-me-in-production"},
    {"auth_secret_key": "short"},
    {"demo_enabled": True},
    {"auth0_issuer": "http://tenant.example.org/"},
    {"auth0_audience": ""},
    {"cors_origins": ["*"]},
    {"cors_origins": ["http://localhost:8081"]},
    {"auth_token_ttl_seconds": 0},
    {"app_env": "prodution"},
])
def test_settings_fail_closed(override):
    args = dict(app_env="production", auth_secret_key=secrets.token_urlsafe(48),
                auth0_issuer=ISSUER, auth0_audience=AUDIENCE)
    with pytest.raises(ValidationError) as error:
        Settings(_env_file=None, **(args | override))
    assert args["auth_secret_key"] not in str(error.value)


def test_malformed_expired_and_revoked_credentials(client, db_session):
    headers = local_worker(client, "local-one")
    token = headers["Authorization"].split()[1]
    settings = client.app.state.settings
    claims = jwt.decode(token, settings.auth_secret_key, algorithms=["HS256"],
                        audience="shiftshield-api")
    bad_tokens = ["", "Bearer", "Basic abc", "Bearer x.y.z", "Bearer " + "x" * 5000,
                  "Bearer " + token + "invalid"]
    for changes in ({"exp": int(time.time()) - 1}, {"exp": []}, {"sub": "bad-id"},
                    {"jti": str(uuid.uuid4())}, {"aud": "different"}, {"iss": "different"}):
        invalid = jwt.encode(claims | changes, settings.auth_secret_key, algorithm="HS256")
        bad_tokens.append("Bearer " + invalid)
    for value in bad_tokens:
        response = client.get(API + "/workers/me", headers={"Authorization": value})
        assert response.status_code == 401
        assert response.headers["www-authenticate"] == "Bearer"
        assert response.json()["detail"] == "Invalid or expired credentials"

    assert client.get(API + "/workers/me", headers=headers).status_code == 200
    session = db_session.scalar(select(WorkerSession))
    session.expires_at = int(time.time())
    db_session.commit()
    assert client.get(API + "/workers/me", headers=headers).status_code == 401
    second = local_worker(client, "local-two")
    assert client.post(API + "/auth/logout", headers=second).status_code == 204
    assert client.get(API + "/workers/me", headers=second).status_code == 401


def test_demo_only_shares_builtin_synthetic_workers(client, db_session):
    local_worker(client, "private-fixture")
    db_session.add(Worker(external_auth_id="demo-ravi", is_synthetic=False))
    db_session.commit()
    for response in (client.get(API + "/demo/profiles"), client.post(API + "/demo/profiles/seed")):
        assert response.status_code == 200
        assert {p["worker"]["external_auth_id"] for p in response.json()} == {"demo-arjun", "demo-meera"}
    assert client.post(API + "/workers", json={"external_auth_id": "demo-extra"}).status_code == 409
    assert client.post(API + "/auth/session").status_code == 404


def test_sessions_and_foreign_references(client):
    profiles = client.get(API + "/demo/profiles").json()
    alice, bob = [bearer(p["access_token"]) for p in profiles[:2]]
    sessions = API + "/auth/sessions"
    session = client.get(sessions, headers=alice).json()[0]
    assert session["current"] is True
    path = sessions + "/" + session["id"]
    assert client.delete(path, headers=bob).status_code == 404
    assert client.get(sessions, headers=alice).status_code == 200

    source = client.get(API + "/sources", headers=alice).json()[0]["id"]
    foreign_id = profiles[0]["worker"]["id"]
    assert client.get(API + "/expenses", params={"worker_id": foreign_id}, headers=bob).status_code == 422
    assert client.patch(API + "/workers/me", headers=bob, json={"worker_id": foreign_id}).status_code == 422
    assert client.get(API + "/earnings", params={"source_id": source}, headers=bob).status_code == 403
    for action in ("preview", "commit"):
        result = client.post(API + "/earnings/import/" + action, headers=bob,
                             json={"source_id": source, "csv_content": "date,gross\n2026-01-01,10"})
        assert result.status_code == 403
    for resource in ("obligations", "reserves"):
        record = client.get(API + "/" + resource, headers=alice).json()[0]
        assert client.patch(API + "/" + resource + "/" + record["id"], json={}, headers=bob).status_code == 403

    payment = client.post(API + "/integrations/paytm/payouts", headers=alice, json={
        "incentive_id": "SIM-INC-RAIN-01", "amount": "450.00", "user_confirmed": True,
    }).json()
    ticket = {"subject": "Test payout", "description": "Fixture only",
              "provider_reference": payment["provider_reference"]}
    assert client.post(API + "/trust/grievances", headers=bob, json=ticket).status_code == 404
    assert client.post(API + "/trust/grievances", headers=alice, json=ticket).status_code == 201
    assert client.delete(path, headers=alice).status_code == 204
    assert client.get(sessions, headers=alice).status_code == 401
    assert client.get(sessions, headers=bob).status_code == 200


def test_protected_route_inventory(client):
    public = {
        ("get", "/"), ("get", API + "/health"), ("get", API + "/voice/status"),
        ("get", API + "/demo/profiles"), ("post", API + "/demo/profiles/seed"),
        ("post", API + "/workers"),
    }
    paths = client.app.openapi()["paths"]
    assert {(verb, url) for url, methods in paths.items() for verb, op in methods.items()
            if not op.get("security")} == public


def test_mixed_confirmation_and_scenario_fallback(client):
    people = {p["worker"]["external_auth_id"]: bearer(p["access_token"])
              for p in client.get(API + "/demo/profiles").json()}
    ravi, meera = people["demo-ravi"], people["demo-meera"]
    foreign = client.get(API + "/sources", headers=meera).json()[0]["id"]
    prior = client.get(API + "/earnings", headers=ravi).json()
    entry = {"source_name": "New fixture", "gross_amount": "20",
             "earned_at": "2026-12-01T00:00:00Z"}
    batch = {"confirmed": True, "earnings": [entry, entry | {"source_id": foreign}]}
    assert client.post(API + "/copilot/confirm-entries", headers=ravi, json=batch).status_code == 422
    assert client.get(API + "/earnings", headers=ravi).json() == prior
    result = client.post(API + "/voice/utterance", headers=ravi, json={
        "transcript_text": "What if I earn 35% less next week?",
        "language_hint": "en", "available_cash": "7574.00",
    })
    assert result.status_code == 200
    assert result.json()["copilot_response"]["intent"] == "what_if_scenario"


def test_audit_redaction():
    clean = redact_metadata({
        "authorization": "private",
        "nested": [{"api_key": "private", "text": "Bearer private"}],
        "subject": "OTP is 987654",
        "count": 3,
    })
    assert "private" not in str(clean)
    assert "987654" not in str(clean)
    assert clean["count"] == 3


def test_errors_have_ids_without_private_input(client, caplog):
    private = "private-fixture-123456"
    for body in (b'{"name":', b'{"external_auth_id":["private-fixture-123456"]}', b'\xff'):
        result = client.post(API + "/workers", content=body, headers={"Content-Type": "application/json"})
        assert result.status_code in {400, 422}
        assert private not in result.text
        assert result.json()["request_id"] == result.headers["x-request-id"]

    @client.app.get("/test-internal-error")
    def fail():
        raise RuntimeError(private)

    failure = client.get("/test-internal-error", headers={"X-Request-ID": private})
    assert failure.status_code == 500
    assert failure.headers["x-request-id"] in caplog.text
    assert private not in failure.text + caplog.text


def test_cors_and_request_limits(monkeypatch):
    monkeypatch.setenv("LOGIN_REQUESTS_PER_MINUTE", "1")
    monkeypatch.setenv("REQUESTS_PER_MINUTE", "3")
    get_settings.cache_clear()
    with TestClient(create_app(init_db=False)) as client:
        for origin, status in (("http://localhost:8081", 200), ("https://other.example.org", 400)):
            result = client.options(API + "/workers", headers={
                "Origin": origin, "Access-Control-Request-Method": "POST",
            })
            assert result.status_code == status
            assert result.headers.get("access-control-allow-origin") == (origin if status == 200 else None)
        assert client.post(API + "/workers", json={}).status_code == 422
        limited = client.post(API + "/workers", json={}, headers={"X-Forwarded-For": "192.0.2.2"})
        assert limited.status_code == 429
        assert int(limited.headers["retry-after"]) > 0
        assert client.get("/").status_code == 200
        assert client.get("/").status_code == 429


def test_production_auth0_exchange_and_isolation(monkeypatch, db_session):
    for key, value in {
        "APP_ENV": "production", "AUTH_SECRET_KEY": secrets.token_urlsafe(48),
        "AUTH0_ISSUER": ISSUER, "AUTH0_AUDIENCE": AUDIENCE, "DEMO_ENABLED": "false",
    }.items():
        monkeypatch.setenv(key, value)
    get_settings.cache_clear()
    app = create_app(init_db=False)
    app.dependency_overrides[get_db] = lambda: db_session
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key(), as_dict=True)
    jwks = app.state.identity_provider.keys
    monkeypatch.setattr(jwks, "fetch_data", lambda: {"keys": [jwk | {"kid": "test", "use": "sig"}]})

    def access(**overrides):
        now = int(time.time())
        payload = dict(iss=ISSUER, aud=AUDIENCE, sub="auth0|one", scope="worker:access",
                       iat=now, exp=now + 600)
        return jwt.encode(payload | overrides, key, algorithm="RS256", headers={"kid": "test"})

    legacy = Worker(external_auth_id="auth0|one")
    db_session.add(legacy)
    db_session.commit()
    login = API + "/auth/session"
    with TestClient(app) as client:
        paths = app.openapi()["paths"]
        assert API + "/demo/profiles" not in paths
        assert API + "/workers" not in paths
        assert paths[login]["post"]["security"]
        assert "demo_profiles_url" not in client.get("/").json()
        assert client.get(API + "/demo/profiles").status_code == 404
        assert client.post(API + "/demo/profiles/seed").status_code == 404
        assert client.post(API + "/workers", json={"external_auth_id": "user-a"}).status_code in {404, 405}
        assert client.post(login).status_code == 401
        for invalid in (access(aud="wrong"), access(iss="wrong"), access(scope="other"),
                        access(exp=1), access(sub="service@clients"), access() + "bad"):
            assert client.post(login, headers=bearer(invalid)).status_code == 401

        provider_token = bearer(access())
        first = client.post(login, headers=provider_token)
        assert first.status_code == 200, first.text
        profile = first.json()
        assert profile["worker"]["id"] != str(legacy.id)
        assert not profile["worker"]["is_synthetic"]
        assert client.post(login, headers=provider_token).json() == profile
        one = bearer(profile["access_token"])
        other = client.post(login, headers=bearer(access(sub="auth0|two"))).json()
        two = bearer(other["access_token"])
        assert client.get(API + "/workers/me", headers=one).status_code == 200
        offers = client.get(API + "/opportunities", headers=one, params={"view": "simulation"})
        assert offers.status_code == 200, offers.text
        fallback = offers.json()
        assert fallback["view"] == "history" and fallback["fallback"] == "simulation_unavailable"
        assert fallback["history"]["kind"] == "historical_recorded"
        assert not fallback["offers"] and not fallback["authorized_offers_available"]
        assert not fallback["simulation_available"]
        assert client.get(API + "/workers/me", headers=provider_token).status_code == 401
        second_session = client.post(login, headers=bearer(access(jti="different-login"))).json()
        assert second_session["worker"]["id"] == profile["worker"]["id"]
        assert second_session["access_token"] != profile["access_token"]
        assert len(client.get(API + "/auth/sessions", headers=one).json()) == 2
        assert client.get(API + "/workers/" + profile["worker"]["id"], headers=two).status_code == 403
        assert client.post(API + "/auth/logout", headers=one).status_code == 204
        assert client.post(login, headers=provider_token).status_code == 401
        assert client.get(API + "/workers/me", headers=one).status_code == 401
        still_active = bearer(second_session["access_token"])
        assert client.get(API + "/workers/me", headers=still_active).status_code == 200
        assert client.get(API + "/workers/me", headers=two).status_code == 200

        def offline():
            raise jwt.exceptions.PyJWKClientConnectionError("private provider detail")

        # Model an outage on a cold cache. Cached verification needs no provider call.
        cold_keys = jwt.PyJWKClient(ISSUER + ".well-known/jwks.json")
        monkeypatch.setattr(cold_keys, "fetch_data", offline)
        monkeypatch.setattr(app.state.identity_provider, "keys", cold_keys)
        unavailable = client.post(login, headers=bearer(access()))
        assert unavailable.status_code == 503
        assert "private provider detail" not in unavailable.text
