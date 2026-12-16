"""FastAPI application entry point for ShiftShield Milestone 1."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from functools import partial
import logging
import os
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.staticfiles import StaticFiles
from sqlalchemy import inspect

from app.api.routes import (
    auth,
    bank,
    briefing,
    consent,
    copilot,
    demo,
    digital_twin,
    earnings,
    expenses,
    gmail,
    extract,
    forecasts,
    health,
    income_shock,
    insurance,
    ledger,
    obligations,
    opportunities,
    partner_applications,
    passport,
    paytm,
    savings,
    scamshield,
    scenarios,
    settlements,
    sources,
    summary,
    trust,
    profitability,
    voice,
    workers,
)
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.http import install_http_controls, reject_worker_selector
from app.integrations.auth0 import Auth0Adapter
from app.models.reconciliation_v1 import change_candidates
from app.models.evidence_v1 import upgrade_columns
from app.models.ledger_backfill_v1 import backfill, create_parent_indexes
from app.services.proactive_briefing import scheduler_manager
from app.services.ingestion import drain
from app.services.notifications import dispatch_durable_briefing_sweep
from app.services.trust_evidence import prune_expired


_SCHEDULER_OWNER_ID = f"api-{os.getpid()}"


def _run_scheduled_briefing_sweep() -> None:
    """Periodic leased APScheduler job dispatching durable notifications and pruning expired evidence."""
    with SessionLocal() as db:
        prune_expired(db)
        dispatch_durable_briefing_sweep(db, owner_id=_SCHEDULER_OWNER_ID)
        scheduler_manager.last_run_at = datetime.now(timezone.utc)


def initialize_local_database(local_engine) -> None:
    """Upgrade unversioned SQLite demos without altering Alembic-managed stores."""
    with local_engine.begin() as bind:
        bind.exec_driver_sql("BEGIN IMMEDIATE")
        existing = set(inspect(bind).get_table_names())
        if "alembic_version" in existing:
            if not {"gmail_oauth_attempts", "candidate_extractions", "reconciliation_changes",
                    "platform_settlements", "settlement_reversals", "work_sessions", "work_session_entries",
                    "forecast_runs", "income_passports", "partner_applications",
                    "insurance_policies", "insurance_claims", "grievance_cases",
                    "scheduler_leases", "notification_preferences", "worker_notifications"} <= existing or "redacted_at" not in {
                column["name"] for column in inspect(bind).get_columns("financial_evidence")
            }:
                raise RuntimeError("Run alembic upgrade head before starting ShiftShield")
            return
        if "transaction_candidates" in existing and "reconciliation_changes" not in existing:
            change_candidates(bind, upgrade=True)
        if "financial_evidence" in existing:
            upgrade_columns(bind)
        Base.metadata.create_all(bind)
        if "ledger_projections" not in existing:
            create_parent_indexes(bind, Base.metadata)
            backfill(bind, Base.metadata)


def create_app(*, init_db: bool = True) -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    @asynccontextmanager
    async def _app_lifespan(_app: FastAPI):
        if init_db and settings.local and settings.database_url.startswith("sqlite"):
            initialize_local_database(engine)
        if init_db and os.getenv("ENABLE_BACKGROUND_SCHEDULER", "true").lower() == "true":
            run_ingestion = (settings.local and settings.demo_enabled) or settings.gmail_enabled
            runner = partial(drain, SessionLocal, settings) if run_ingestion else None
            scheduler_manager.start(_run_scheduled_briefing_sweep, runner)
        try:
            yield
        finally:
            if init_db:
                scheduler_manager.stop()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="ShiftShield standalone backend — Milestone 1 deterministic financial core",
        lifespan=_app_lifespan,
        dependencies=[Depends(reject_worker_selector)],
    )

    app.state.settings = settings
    if settings.gmail_enabled:
        for name in ("httpx", "httpcore"):
            logging.getLogger(name).setLevel(logging.WARNING)
    install_http_controls(app, settings)

    prefix = settings.api_prefix
    web_dist = Path(__file__).resolve().parents[2] / "mobile" / "dist"
    serve_web = os.getenv("SERVE_WEB_DIST", "").lower() == "true" and web_dist.is_dir()

    def _root_info() -> dict:
        """Provide API navigation links."""
        links = {
            "app": settings.app_name,
            "status": "running",
            "docs_url": "/docs",
            "health_url": f"{prefix}/health",
        }
        if settings.demo_enabled:
            links["demo_profiles_url"] = f"{prefix}/demo/profiles"
        return links

    if not serve_web:
        @app.get("/", tags=["root"])
        def root() -> dict:
            """Provide API navigation links at the server root."""
            return _root_info()
    else:
        @app.get("/api", tags=["root"])
        def api_root() -> dict:
            """Provide API navigation links when web UI is mounted at root."""
            return _root_info()

    app.include_router(health.router, prefix=prefix)
    app.include_router(auth.router, prefix=prefix)
    if settings.demo_enabled:
        app.include_router(demo.router, prefix=prefix)
        app.include_router(workers.local_router, prefix=prefix)
    if not settings.local:
        app.state.identity_provider = Auth0Adapter(settings)
        app.include_router(auth.provider_router, prefix=prefix)
    app.include_router(workers.router, prefix=prefix)
    app.include_router(sources.router, prefix=prefix)
    app.include_router(earnings.router, prefix=prefix)
    app.include_router(expenses.router, prefix=prefix)
    app.include_router(ledger.router, prefix=prefix)
    app.include_router(bank.router, prefix=prefix)
    app.include_router(gmail.router, prefix=prefix)
    app.include_router(obligations.router, prefix=prefix)
    app.include_router(summary.router, prefix=prefix)
    app.include_router(income_shock.router, prefix=prefix)
    app.include_router(scenarios.router, prefix=prefix)
    app.include_router(digital_twin.router, prefix=prefix)
    app.include_router(forecasts.router, prefix=prefix)
    app.include_router(briefing.router, prefix=prefix)
    app.include_router(copilot.router, prefix=prefix)
    app.include_router(extract.router, prefix=prefix)
    app.include_router(voice.router, prefix=prefix)
    app.include_router(scamshield.router, prefix=prefix)
    app.include_router(consent.router, prefix=prefix)
    app.include_router(paytm.router, prefix=prefix)
    app.include_router(trust.router, prefix=prefix)
    app.include_router(settlements.router, prefix=prefix)
    app.include_router(profitability.router, prefix=prefix)
    app.include_router(opportunities.router, prefix=prefix)
    app.include_router(passport.router, prefix=prefix)
    app.include_router(partner_applications.router, prefix=prefix)
    app.include_router(insurance.router, prefix=prefix)
    app.include_router(savings.router, prefix=prefix)
    if serve_web:
        app.mount("/", StaticFiles(directory=web_dist, html=True), name="web")
    return app


app = create_app()
