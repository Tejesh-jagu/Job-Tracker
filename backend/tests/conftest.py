"""Pytest fixtures for JobTrack API tests."""

from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.db.session import get_db
from app.main import create_app
from app.models import Base


@pytest.fixture(autouse=True)
def disable_background_schedulers(monkeypatch: pytest.MonkeyPatch) -> None:
    """Prevent FastAPI lifespan background loops from running during unit/API tests."""
    monkeypatch.setattr(settings, "GMAIL_SYNC_ENABLED", False)
    monkeypatch.setattr(settings, "REMINDER_CHECK_ENABLED", False)


@pytest.fixture
def client() -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient with a clean dependency state."""
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def mock_db_session() -> MagicMock:
    """Provide a mocked SQLAlchemy Session for unit tests."""
    return MagicMock(spec=Session)


@pytest.fixture
def db_session_factory() -> Generator[sessionmaker[Session], None, None]:
    """Create an isolated in-memory SQLite database schema for integration tests."""
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    try:
        yield TestingSessionLocal
    finally:
        Base.metadata.drop_all(bind=engine)
        engine.dispose()


@pytest.fixture
def db_session(db_session_factory: sessionmaker[Session]) -> Generator[Session, None, None]:
    """Provide a SQLAlchemy session connected to the isolated test database."""
    session = db_session_factory()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def auth_client(db_session_factory: sessionmaker[Session]) -> Generator[TestClient, None, None]:
    """Provide a TestClient backed by the isolated test database."""
    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
