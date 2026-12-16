"""Health, readiness, and redacted operational metrics endpoints (Phase 29)."""

from datetime import timedelta

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.ledger import (
    IngestionJob,
    SchedulerLease,
    TransactionCandidate,
    WorkerNotification,
)
from app.models.tables import AuditEvent, Worker, utcnow
from app.services.proactive_briefing import scheduler_manager

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check(request: Request, db: Session = Depends(get_db)) -> dict:
    """Verify API, database connectivity, and scheduler readiness."""
    settings = request.app.state.settings
    db.execute(text("SELECT 1"))
    return {
        "status": "ok",
        "db_connected": True,
        "app": settings.app_name,
        "environment": settings.app_env,
        "payout_provider_mode": settings.payout_provider_mode,
        "scheduler_mode": scheduler_manager.status_label,
    }


@router.get("/health/metrics")
def operational_metrics(
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> dict:
    """Return worker-scoped ingestion, reconciliation backlog, MCP errors, and freshness counts."""
    wid = current_worker.id
    since = utcnow() - timedelta(hours=24)

    jobs_pending = (
        db.scalar(
            select(func.count())
            .select_from(IngestionJob)
            .where(IngestionJob.worker_id == wid, IngestionJob.status.in_(("queued", "retry", "running")))
        )
        or 0
    )
    recon_backlog = (
        db.scalar(
            select(func.count())
            .select_from(TransactionCandidate)
            .where(TransactionCandidate.worker_id == wid, TransactionCandidate.review_state == "pending")
        )
        or 0
    )
    mcp_errors = (
        db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(
                AuditEvent.worker_id == wid,
                AuditEvent.event_type.in_(("mcp_tool_failed", "mcp_tool_timeout", "mcp_copilot_failed")),
                AuditEvent.created_at >= since,
            )
        )
        or 0
    )
    notifications_delivered = (
        db.scalar(
            select(func.count())
            .select_from(WorkerNotification)
            .where(WorkerNotification.worker_id == wid, WorkerNotification.status == "delivered")
        )
        or 0
    )
    lease = db.get(SchedulerLease, "daily_briefing_sweep")
    return {
        "worker_id": str(wid),
        "ingestion_jobs_pending": int(jobs_pending),
        "reconciliation_backlog": int(recon_backlog),
        "mcp_errors_24h": int(mcp_errors),
        "notifications_delivered": int(notifications_delivered),
        "scheduler_lease_status": lease.last_status if lease else "unscheduled",
        "scheduler_last_run_at": lease.last_run_at.isoformat() if (lease and lease.last_run_at) else None,
    }
