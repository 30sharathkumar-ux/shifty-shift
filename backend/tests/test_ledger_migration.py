"""Exercise real online migrations with independent databases and historical readers."""

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from uuid import uuid5

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import func, inspect, select
from sqlalchemy.orm import Session

from app.api.routes.summary import get_net_earnings_summary
from app.core.database import build_engine
from app.main import initialize_local_database
from app.models.ledger import CanonicalTransaction, LedgerProjection
from app.models.tables import Earning, Expense, IncomeSource, Worker

HEAD = "0017_background_notifications"
OLD = "0003_worker_sessions"
ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def store(tmp_path):
    url = f"sqlite:///{(tmp_path / 'upgrade.db').as_posix()}"
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "alembic"))
    config.set_main_option("sqlalchemy.url", url)
    engine = build_engine(url)
    yield config, engine
    engine.dispose()


def test_fresh_upgrade_and_forward_only_policy(store):
    config, engine = store
    command.upgrade(config, "head")
    command.check(config)
    command.downgrade(config, "0004_canonical_ledger")
    with pytest.raises(RuntimeError, match="Forward-only"):
        command.downgrade(config, OLD)
    command.upgrade(config, HEAD)
    with engine.connect() as connection:
        assert connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == HEAD
        assert connection.scalar(select(func.count()).select_from(CanonicalTransaction)) == 0


@pytest.mark.parametrize("versioned", [True, False])
def test_phase08_upgrade_keeps_evidence_and_extraction(store, versioned):
    from app.models.ledger import CandidateExtraction, FinancialEvidence, TransactionCandidate
    from app.models.tables import ConsentRecord
    from app.schemas.jobs import QueueEvent
    from app.schemas.ledger import ConnectionCreate
    from app.services import inbox

    config, engine = store
    command.upgrade(config, HEAD)
    with Session(engine) as db:
        worker = Worker(external_auth_id="phase08", is_synthetic=True)
        db.add(worker)
        db.flush()
        consent = ConsentRecord(worker_id=worker.id, data_source="Synthetic", purpose="testing")
        db.add(consent)
        db.flush()
        connection = inbox.connect(db, worker, ConnectionCreate(
            consent_id=consent.id, provider="synthetic", scope="fixture_import",
        ))
        db.flush()
        row = inbox.ingest(db, worker, QueueEvent(
            parser="sms", connection_id=connection.id, direction="credit", economic_type="payout_receipt",
            external_id="phase08-notification", amount="850.01", currency="INR",
            occurred_at="2026-12-10T00:00:00+05:30",
        ), None)
        row.transaction_id = inbox.post_candidate(db, worker, row)
        row.version, row.review_state = 2, "confirmed"
        db.flush()
        db.get(CanonicalTransaction, row.transaction_id).recorded_via = None
        db.commit()

    def read():
        with engine.connect() as connection:
            return [connection.execute(select(model.__table__)).one()
                    for model in (FinancialEvidence, TransactionCandidate, CandidateExtraction, CanonicalTransaction)]

    before = read()
    command.downgrade(config, "0007_extractions")
    if versioned:
        command.upgrade(config, HEAD)
        command.check(config)
    else:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE alembic_version")
        initialize_local_database(engine)
    assert read() == before
    with engine.connect() as connection:
        assert not connection.exec_driver_sql("PRAGMA foreign_key_check").all()


def seed_legacy(engine):
    instant = datetime(2026, 12, 13, 18, 30, tzinfo=timezone.utc)
    with Session(engine) as db:
        for label in ("fixture-1", "fixture-2"):
            worker = Worker(external_auth_id=label, is_synthetic=label == "fixture-1")
            source = IncomeSource(worker=worker, source_name="Fictional", work_category="delivery")
            db.add(worker)
            db.flush()
            for reference, gross in (("a", "830.02"), ("b", "830.02"), ("c", "0.00")):
                db.add(Earning(
                    worker_id=worker.id, source_id=source.id, reference_id=reference,
                    gross_amount=Decimal(gross), tip_amount=Decimal("0.01"),
                    incentive_amount=Decimal("19.97"), deduction_amount=Decimal("2.31"),
                    earned_at=instant, payout_at=instant.replace(day=15),
                    data_provenance="imported", verification_status="imported",
                ))
            for kind in ("work_related", "household", "financial_obligation", "other"):
                db.add(Expense(
                    worker_id=worker.id, category="fixture", expense_type=kind,
                    amount=Decimal("1.09"), spent_at=instant.replace(minute=29),
                ))
        db.commit()


def snapshot(engine):
    with Session(engine) as db:
        rows = [db.execute(select(table.__table__).order_by(table.id)).all()
                for table in (Earning, Expense)]
        summaries = {
            (worker.id, start): get_net_earnings_summary(start, None, "INR", worker, db).model_dump(mode="json")
            for worker in db.scalars(select(Worker))
            for start in (None, datetime(2026, 12, 13, 18, 30, tzinfo=timezone.utc))
        }
        return rows, summaries


@pytest.mark.parametrize("versioned", [True, False])
def test_upgrade_preserves_every_row_and_worker_period_summary(store, versioned):
    config, engine = store
    command.upgrade(config, OLD)
    seed_legacy(engine)
    before = snapshot(engine)
    if versioned:
        with pytest.raises(RuntimeError, match="alembic upgrade"):
            initialize_local_database(engine)
        command.upgrade(config, HEAD)
        command.upgrade(config, "head")
    else:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE alembic_version")
        initialize_local_database(engine)
        initialize_local_database(engine)
    assert snapshot(engine) == before
    with Session(engine) as db:
        entries = db.execute(select(CanonicalTransaction, LedgerProjection).join(
            LedgerProjection, CanonicalTransaction.id == LedgerProjection.transaction_id,
        )).all()
        assert len(entries) == 14
        for event, link in entries:
            original = link.earning_id or link.expense_id
            assert event.id == uuid5(link.worker_id, f"{event.economic_type}:{original}")
            assert event.review_state == "legacy" and event.status == "posted"
            assert event.received_at is None
            assert event.mode == ("synthetic" if db.get(Worker, link.worker_id).is_synthetic else "sandbox")
            if link.earning_id:
                row = db.get(Earning, link.earning_id)
                assert event.amount == row.gross_amount + Decimal("19.98")
                assert event.deduction_amount == Decimal("2.31")
                assert event.effective_date == date(2026, 12, 14)
                assert event.payout_at == row.payout_at
            else:
                assert event.amount == Decimal("1.09")
                assert event.effective_date == date(2026, 12, 13)
        assert db.connection().exec_driver_sql("PRAGMA foreign_key_check").all() == []


def test_invalid_legacy_ownership_aborts_and_can_be_repaired(store):
    config, engine = store
    command.upgrade(config, OLD)
    seed_legacy(engine)
    with Session(engine) as db:
        broken = db.scalar(select(Earning))
        original = broken.source_id
        broken.source_id = db.scalar(select(IncomeSource.id).where(IncomeSource.worker_id != broken.worker_id))
        db.commit()
        row_id = broken.id
    with pytest.raises(RuntimeError, match="ownership"):
        command.upgrade(config, "head")
    assert "canonical_transactions" not in inspect(engine).get_table_names()
    with Session(engine) as db:
        assert db.connection().exec_driver_sql("SELECT version_num FROM alembic_version").scalar() == OLD
        assert db.scalar(select(func.count()).select_from(Earning)) == 6
        db.get(Earning, row_id).source_id = original
        db.commit()
    command.upgrade(config, "head")
    with Session(engine) as db:
        assert db.scalar(select(func.count()).select_from(CanonicalTransaction)) == 14
