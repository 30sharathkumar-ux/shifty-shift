"""Pytest fixtures providing isolated database and FastAPI TestClient."""

from collections.abc import Generator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import create_app


@pytest.fixture(autouse=True)
def _isolate_settings_from_local_dotenv(monkeypatch):
    """Prevent local developer .env keys from triggering live network calls during pytest."""
    monkeypatch.setitem(Settings.model_config, "env_file", None)
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEMO_ENABLED", "true")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    for var in (
        "AUTH_SECRET_KEY",
        "AUTH_TOKEN_TTL_SECONDS",
        "AUTH0_ISSUER",
        "AUTH0_AUDIENCE",
        "CORS_ORIGINS",
        "REQUESTS_PER_MINUTE",
        "LOGIN_REQUESTS_PER_MINUTE",
        "LLM_PROVIDER",
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "SPEECH_PROVIDER",
        "SARVAM_API_KEY",
        "GMAIL_ENABLED",
        "GMAIL_PROVIDER_APPROVED",
        "GMAIL_WORKER_ID",
        "GMAIL_TEST_ACCOUNT",
        "GMAIL_SENDER",
        "GMAIL_LABEL_ID",
        "GMAIL_CLIENT_ID",
        "GMAIL_CLIENT_SECRET",
        "GMAIL_REDIRECT_URI",
        "GMAIL_TOKEN_KEY",
    ):
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    db_file = tmp_path / "test_shiftshield.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        future=True,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_connection, _record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    app = create_app(init_db=False)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
