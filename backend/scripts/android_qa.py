"""Seed and serve the isolated synthetic Android QA sandbox."""

import argparse
import os
from datetime import datetime, time, timedelta
from decimal import Decimal
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
QA_DATABASE = BACKEND.parent / ".qa" / "android-phone.sqlite3"
FIXTURE_VERSION = "android-phone-v1"


def configure():
    from app.core.config import Settings, get_settings

    # Never read a developer's backend .env or inherit provider credentials.
    Settings.model_config["env_file"] = None
    for name in tuple(os.environ):
        if name.startswith("GMAIL_"):
            os.environ.pop(name)
    os.environ.update(
        APP_NAME="ShiftShield Android QA", APP_ENV="development", DEMO_ENABLED="true", API_PREFIX="/api/v1",
        DATABASE_URL=f"sqlite:///{QA_DATABASE.as_posix()}",
        CORS_ORIGINS='["http://127.0.0.1:8081","http://localhost:8081"]',
        PAYOUT_PROVIDER_MODE="mock", LLM_PROVIDER="deterministic_fallback",
        SPEECH_PROVIDER="unconfigured", AUTH_SECRET_KEY="", AUTH0_ISSUER="", AUTH0_AUDIENCE="",
        GEMINI_API_KEY="", OPENAI_API_KEY="", SARVAM_API_KEY="",
        GMAIL_ENABLED="false", GMAIL_PROVIDER_APPROVED="false",
    )
    get_settings.cache_clear()


def seed():
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import select

    from app.core.database import SessionLocal
    from app.models.ledger_backfill_v1 import KOLKATA
    from app.models.tables import AuditEvent, ConsentRecord, Earning, Expense, IncomeSource
    from app.schemas.jobs import QueueEvent
    from app.schemas.ledger import CandidateReview, ConnectionCreate, EarningBreakdown, SettlementDetails
    from app.schemas.profitability import SessionInput
    from app.schemas.reconciliation import ResolvePending
    from app.schemas.settlements import Create, Payment
    from app.services import inbox, ledger, profitability, reconciliation, settlements
    from app.services.audit import record_audit_event
    from app.services.seed_profiles import seed_synthetic_profiles

    QA_DATABASE.parent.mkdir(parents=True, exist_ok=True)
    config = Config(str(BACKEND / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND / "alembic"))
    command.upgrade(config, "head")

    with SessionLocal() as db:
        profiles = seed_synthetic_profiles(db)
        worker = next(row for row in profiles if row.external_auth_id == "demo-ravi")
        with inbox.mutation(db):
            reconciliation.serialize(db, worker.id)
            exists = db.scalar(select(AuditEvent.id).where(
                AuditEvent.worker_id == worker.id, AuditEvent.resource_type == "android_qa",
                AuditEvent.resource_id == FIXTURE_VERSION,
            ).limit(1))
            if exists:
                return

            def source(name, category):
                row = IncomeSource(worker_id=worker.id, source_name=name, work_category=category,
                                   connection_type="csv_import", connection_status="active")
                db.add(row)
                db.flush()
                grant = ConsentRecord(worker_id=worker.id, data_source=name, purpose="Synthetic Android QA",
                                      data_categories=["earnings", "expenses", "receipts"], consent_status="granted")
                db.add(grant)
                db.flush()
                return row, grant

            delivery, grant = source("QA Fictional Delivery", "delivery")
            rider, _ = source("QA Fictional Rides", "driver")
            connection = inbox.connect(db, worker, ConnectionCreate(
                consent_id=grant.id, provider="synthetic", scope="fixture_import",
            ))
            db.flush()

            today = datetime.now(KOLKATA).date()

            def at(day, hour=10):
                return datetime.combine(today + timedelta(days=day), time(hour), KOLKATA)

            def observe(label, amount, parser, *, review=True, day=-2, link=None, separate=False, **fields):
                values = dict(parser=parser, connection_id=connection.id, external_id=f"PHONE-QA-{label}",
                              amount=amount, currency="INR", occurred_at=at(day), direction="credit",
                              economic_type="payout_receipt")
                candidate = inbox.ingest(db, worker, QueueEvent(**(values | fields)), None)
                db.flush()
                if not review:
                    return None
                resolution = (ResolvePending(action="separate" if separate else "link", candidate_id=candidate.id,
                              transaction_id=link, revision=reconciliation.revision(db, worker.id))
                              if link or separate else None)
                return inbox.review(db, worker, candidate.id, CandidateReview(
                    decision="confirm", version=candidate.version,
                ), resolution=resolution).transaction_id

            # Three fictional observations resolve to one ₹850 receipt. The
            # Gmail parser snapshot is a local fixture on a synthetic grant.
            first_receipt = None
            for channel in ("message", "sms", "gmail"):
                first_receipt = observe(f"shared850-{channel}", "850.00", channel, link=first_receipt,
                                        reference="PHONE-QA-REF-0850", masked_account="****0134")
            observe("distinct850", "850.00", "message", separate=True, reference="PHONE-QA-REF-0851", masked_account="****0134")
            observe("pending-gmail", "125.01", "gmail", review=False, reference="PHONE-QA-GMAIL-1")

            earning_id = observe("settlement-document", "3400.00", "document", day=-2,
                source_id=delivery.id, economic_type="earning", breakdown=EarningBreakdown(
                    gross_amount="3100.00", incentive_amount="250.00", tip_amount="50.00",
                    deduction_amount="200.00", payout_at=at(1), settlement=SettlementDetails(
                        bonus_amount="50.00", expected_payout="3200.00", expected_payout_at=at(1),
                    ),
                ))
            receipt = observe("settlement-partial", "2800.00", "message", reference="PHONE-QA-REF-2800", day=-1)
            observe("settlement-later", "300.00", "message", reference="PHONE-QA-REF-0300", day=-1)
            tracked = settlements.create(db, worker, Create(
                earning_id=earning_id, due_date=today + timedelta(days=1), expected_amount="3200.00",
            ))
            settlements.apply_update(db, worker, tracked, Payment(
                action="receipt", version=tracked.version, transaction_id=receipt, amount="2800.00",
            ), False)

            def earning(src, moment, amount):
                return Earning(worker_id=worker.id, source_id=src.id, earned_at=moment,
                    currency="INR", gross_amount=Decimal(amount), incentive_amount=Decimal("0.00"),
                    tip_amount=Decimal("0.00"), deduction_amount=Decimal("0.00"),
                    data_provenance="manual", verification_status="manual")

            def cost(moment, amount, category):
                return Expense(worker_id=worker.id, amount=Decimal(amount), currency="INR", spent_at=moment,
                               category=category, expense_type="work_related", source="manual", data_provenance="manual")

            for offset in (-5, -4):
                start_a, start_b = at(offset, 6), at(offset, 9)
                a, b, c = ledger.post_records(db, worker, [
                    earning(delivery, start_a, "220.01"), earning(rider, start_b, "150.00"),
                    cost(start_a, "20.01", "QA Fuel"),
                ])
                for platform, moment, hours, event, expenses in (
                    (delivery, start_a, 2, a, [c]), (rider, start_b, 1, b, []),
                ):
                    profitability.replace(db, worker, SessionInput(
                        source_id=platform.id, work_date=moment.date(), started_at=moment,
                        ended_at=moment + timedelta(hours=hours), distance_km="10.000",
                        earning_ids=[event], expense_ids=expenses, costs_reviewed=True,
                        incentive_context="standard", confirmed=True,
                    ))
            ledger.post_records(db, worker, [cost(at(-5), "35.11", "QA Shared fuel")])
            record_audit_event(db, worker_id=worker.id, actor_type="system", event_type="qa_fixtures_seeded",
                               resource_type="android_qa", resource_id=FIXTURE_VERSION)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed-only", action="store_true", help="Migrate and seed without starting the server")
    args = parser.parse_args()
    configure()
    seed()
    print(f"Android QA database: {QA_DATABASE}", flush=True)
    if not args.seed_only:
        import uvicorn

        uvicorn.run("app.main:app", host="127.0.0.1", port=8002)


if __name__ == "__main__":
    main()
