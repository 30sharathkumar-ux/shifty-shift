"""Phase 26 verification tests: Durable leased scheduler, consent gating, quiet hours, and privacy."""

from datetime import datetime, timedelta, timezone
import re
import uuid

from app.models.ledger import WorkerNotification
from app.models.tables import Worker, utcnow
from app.services.notifications import (
    acquire_scheduler_lease,
    dispatch_durable_briefing_sweep,
)


def _create_worker(client, suffix: str):
    w = client.post(
        "/api/v1/workers",
        json={"name": f"Notif {suffix}", "external_auth_id": f"p26-{suffix}", "is_synthetic": True},
    ).json()
    return w["worker"]["id"], {"Authorization": f"Bearer {w['access_token']}"}


def test_duplicate_scheduler_instances_do_not_double_send(db_session, client):
    wid_str, headers = _create_worker(client, "lease")
    wid = uuid.UUID(wid_str)
    src = client.post(
        "/api/v1/sources",
        headers=headers,
        json={"source_name": "Swiggy", "work_category": "delivery"},
    ).json()
    client.post(
        "/api/v1/earnings",
        headers=headers,
        json={"source_id": src["id"], "gross_amount": "1200.00", "earned_at": "2026-12-12T10:00:00Z"},
    )

    day_noon_utc = datetime(2026, 12, 12, 7, 0, tzinfo=timezone.utc)  # 12:30 IST (non-quiet hour)
    assert acquire_scheduler_lease(
        db_session, job_name="daily_briefing_sweep", owner_id="sched-a", now=day_noon_utc
    )
    db_session.commit()

    # Competing scheduler instance cannot steal an active lease
    competing = dispatch_durable_briefing_sweep(
        db_session, owner_id="sched-b", as_of_utc=day_noon_utc + timedelta(seconds=10), worker_id_filter=wid
    )
    assert competing.lease_acquired is False
    assert competing.sent_count == 0

    # Active owner dispatches once, and re-run for same day is idempotent (no double send)
    first = dispatch_durable_briefing_sweep(
        db_session, owner_id="sched-a", as_of_utc=day_noon_utc + timedelta(seconds=15), worker_id_filter=wid
    )
    assert first.lease_acquired is True
    assert first.sent_count == 1

    second = dispatch_durable_briefing_sweep(
        db_session, owner_id="sched-a", as_of_utc=day_noon_utc + timedelta(minutes=20), worker_id_filter=wid
    )
    assert second.sent_count == 0
    assert second.skipped_duplicate_count == 1

    notifs = client.get("/api/v1/briefing/notifications", headers=headers).json()
    assert len(notifs) == 1
    # Lock-screen / default push text contains NO Rupee/INR numbers
    assert not re.search(r"(₹|INR|Rs\.?)\s*\d", notifs[0]["body_preview"])
    assert not re.search(r"(₹|INR|Rs\.?)\s*\d", notifs[0]["title"])


def test_quiet_hours_revoked_consent_and_missed_job_recovery(db_session, client):
    wid_str, headers = _create_worker(client, "prefs")
    wid = uuid.UUID(wid_str)

    # Set quiet hours 22..7 and opt in -> quiet hour at 23:30 IST (18:00 UTC) suppresses send
    pref = client.put(
        "/api/v1/briefing/preferences",
        headers=headers,
        json={"opted_out": False, "quiet_hours_start": 22, "quiet_hours_end": 7, "daily_limit": 2},
    )
    assert pref.status_code == 200

    quiet_utc = datetime(2026, 12, 12, 18, 0, tzinfo=timezone.utc)  # 23:30 IST
    q_res = dispatch_durable_briefing_sweep(
        db_session, owner_id="sched-q", as_of_utc=quiet_utc, worker_id_filter=wid
    )
    assert q_res.sent_count == 0
    assert q_res.suppressed_count == 1

    # Seed a failed notification and verify sweep recovers missed delivery cleanly
    failed = WorkerNotification(
        id=uuid.uuid4(),
        worker_id=wid,
        category="briefing",
        idempotency_key="briefing:2026-12-11-missed",
        title="ShiftShield Daily Check-In",
        body_preview="Missed reminder ready to view.",
        channel="in_app",
        status="failed",
        attempts=1,
        scheduled_for=datetime(2026, 12, 11, 8, 0, tzinfo=timezone.utc).date(),
        created_at=utcnow(),
    )
    db_session.add(failed)
    db_session.commit()

    rec_utc = datetime(2026, 12, 12, 7, 0, tzinfo=timezone.utc)
    rec_res = dispatch_durable_briefing_sweep(
        db_session, owner_id="sched-q", as_of_utc=rec_utc, worker_id_filter=wid
    )
    assert rec_res.sent_count >= 1
    db_session.refresh(failed)
    assert failed.status == "delivered"
    assert failed.attempts == 2

    # Revoking proactive_notifications consent stops future notifications
    from app.models.tables import ConsentRecord

    crec = ConsentRecord(
        id=uuid.uuid4(),
        worker_id=wid,
        data_source="proactive_notifications",
        purpose="Daily check-in",
        consent_status="active",
        granted_at=utcnow(),
    )
    db_session.add(crec)
    db_session.commit()
    rev_resp = client.post(f"/api/v1/consent/{crec.id}/revoke", headers=headers)
    assert rev_resp.status_code == 200

    next_day = datetime(2026, 12, 13, 7, 0, tzinfo=timezone.utc)
    rev_res = dispatch_durable_briefing_sweep(
        db_session, owner_id="sched-q", as_of_utc=next_day, worker_id_filter=wid
    )
    assert rev_res.sent_count == 0
    assert rev_res.suppressed_count == 1
