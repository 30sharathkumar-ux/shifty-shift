"""Tests for synthetic worker profiles and Alembic migration compatibility."""

from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect


def test_seed_synthetic_profiles_is_idempotent(client):
    root_resp = client.get("/")
    assert root_resp.status_code == 200
    assert root_resp.json()["docs_url"] == "/docs"

    first = client.post("/api/v1/demo/profiles/seed")
    assert first.status_code == 200
    profiles = first.json()
    assert len(profiles) == 3

    auth_ids = {p["worker"]["external_auth_id"] for p in profiles}
    assert auth_ids == {"demo-ravi", "demo-meera", "demo-arjun"}
    assert all(p["worker"]["is_synthetic"] is True for p in profiles)

    # Re-seeding returns the same 3 workers without error or duplication
    second = client.post("/api/v1/demo/profiles/seed")
    assert second.status_code == 200
    assert {p["worker"]["id"] for p in second.json()} == {p["worker"]["id"] for p in profiles}

    # Check Ravi's net-earnings summary works and flags synthetic demo data
    ravi = next(p for p in profiles if p["worker"]["external_auth_id"] == "demo-ravi")
    headers = {"Authorization": f"Bearer {ravi['access_token']}"}

    summary_resp = client.get("/api/v1/summary/net-earnings", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    assert summary["is_synthetic_profile"] is True
    assert Decimal(summary["gross_recorded_income"]) > Decimal("0.00")
    assert Decimal(summary["recorded_work_expenses"]) > Decimal("0.00")
    assert Decimal(summary["upcoming_essential_obligations"]) == Decimal("5200.00")
    assert any("synthetic demo data" in w for w in summary["warnings"])


def test_alembic_initial_migration_applies_cleanly(tmp_path: Path):
    db_file = tmp_path / "alembic_check.db"
    backend_dir = Path(__file__).resolve().parents[1]
    cfg = Config(str(backend_dir / "alembic.ini"))
    cfg.set_main_option("script_location", str(backend_dir / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file}")

    command.upgrade(cfg, "head")

    from sqlalchemy import create_engine

    engine = create_engine(f"sqlite:///{db_file}")
    tables = set(inspect(engine).get_table_names())
    engine.dispose()

    expected = {
        "workers",
        "worker_categories",
        "income_sources",
        "earnings",
        "expenses",
        "obligations",
        "savings_goals",
        "financial_alerts",
        "scenario_runs",
        "consent_records",
        "audit_events",
    }
    assert expected.issubset(tables)
