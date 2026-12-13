import pytest
from fastapi.testclient import TestClient

from backend.main import app


@pytest.fixture
def client():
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
        h = {"Authorization": "Bearer " + res.json()["token"]}
        sessions.append(h)
        return h

    yield make
    for h in sessions:
        client.post("/api/delete", headers=h, json={"confirm": True})
