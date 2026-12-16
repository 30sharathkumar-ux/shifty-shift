"""Separated background scheduler & ingestion worker entrypoint (Phases 26 & 29)."""

import os
import signal
import time

from app.core.config import get_settings
from app.core.database import SessionLocal
from app.services.ingestion import drain
from app.services.notifications import dispatch_durable_briefing_sweep
from app.services.trust_evidence import prune_expired


_STOP = False


def _handle_signal(_signum, _frame) -> None:
    global _STOP
    _STOP = True


def run_worker_cycle(owner_id: str | None = None, session_factory=None) -> None:
    """Execute one bounded cycle of evidence pruning, notifications, and inbox ingestion."""
    settings = get_settings()
    oid = owner_id or f"worker-{os.getpid()}"
    sf = session_factory or SessionLocal
    with sf() as db:
        prune_expired(db)
        dispatch_durable_briefing_sweep(db, owner_id=oid)
    if (settings.local and settings.demo_enabled) or settings.gmail_enabled:
        drain(sf, settings)


def main() -> None:
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)
    poll_seconds = int(os.getenv("WORKER_POLL_SECONDS", "30"))
    while not _STOP:
        run_worker_cycle()
        for _ in range(poll_seconds):
            if _STOP:
                break
            time.sleep(1)


if __name__ == "__main__":
    main()
