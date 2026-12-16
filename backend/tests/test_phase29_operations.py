"""Phase 29 operations, health readiness, operational metrics, and separated worker tests."""

from app.worker import run_worker_cycle


def test_health_readiness_and_authenticated_metrics(client):
    h = client.get("/api/v1/health")
    assert h.status_code == 200
    body = h.json()
    assert body["status"] == "ok"
    assert body["db_connected"] is True

    # Metrics endpoint requires auth
    assert client.get("/api/v1/health/metrics").status_code == 401

    w = client.post(
        "/api/v1/workers",
        json={"name": "Ops Worker", "external_auth_id": "p29-ops", "is_synthetic": True},
    ).json()
    headers = {"Authorization": f"Bearer {w['access_token']}"}
    m = client.get("/api/v1/health/metrics", headers=headers)
    assert m.status_code == 200
    mdata = m.json()
    assert mdata["worker_id"] == w["worker"]["id"]
    assert "ingestion_jobs_pending" in mdata
    assert "reconciliation_backlog" in mdata
    assert "mcp_errors_24h" in mdata
    assert "notifications_delivered" in mdata


def test_separated_worker_cycle_executes_cleanly(db_session):
    from sqlalchemy.orm import sessionmaker

    sf = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)
    run_worker_cycle(owner_id="p29-test-worker", session_factory=sf)
