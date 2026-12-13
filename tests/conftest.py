import pytest
from fastapi.testclient import TestClient

from backend.main import app, hits


@pytest.fixture
def client():
    # Each test starts with an independent per-IP request window.
    hits.clear()
    with TestClient(app) as c:
        yield c


@pytest.fixture
def account(client):
    sessions = []

    def make(name="Ravi", profile=None):
        res = client.post(
            "/api/signup",
            json={
                "confirm": True,
                "demo": None if profile else name,
                "profile": profile,
            },
        )
        assert res.status_code == 200, res.status_code
        h = {"Authorization": "Bearer " + res.json()["token"]}
        sessions.append(h)
        return h

    yield make
    for h in sessions:
        client.post("/api/delete", headers=h, json={"confirm": True})
