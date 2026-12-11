"""Tests for health-check endpoints, CORS policy, and settings validation."""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.session import get_db


@pytest.mark.parametrize("path", ["/health", "/api/v1/health"])
def test_liveness_health_check(client: TestClient, path: str) -> None:
    """Liveness endpoints report healthy service metadata."""
    response = client.get(path)

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "JobTrack API"
    assert "version" in payload
    assert "environment" in payload


@pytest.mark.parametrize("path", ["/health/db", "/api/v1/health/db"])
def test_database_health_check_connected(
    client: TestClient,
    mock_db_session: MagicMock,
    path: str,
) -> None:
    """Database health endpoints return 200 when SELECT 1 succeeds."""
    client.app.dependency_overrides[get_db] = lambda: mock_db_session

    response = client.get(path)

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    mock_db_session.execute.assert_called_once()


def test_database_health_check_disconnected(
    client: TestClient,
    mock_db_session: MagicMock,
) -> None:
    """Database health endpoint returns 503 when PostgreSQL raises SQLAlchemyError."""
    mock_db_session.execute.side_effect = OperationalError("SELECT 1", {}, Exception("down"))
    client.app.dependency_overrides[get_db] = lambda: mock_db_session

    response = client.get("/api/v1/health/db")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "degraded"
    assert payload["database"] == "disconnected"


def test_cors_allows_configured_local_origin(client: TestClient) -> None:
    """Configured frontend origin receives CORS allow-origin header."""
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert response.headers.get("access-control-allow-credentials") == "true"


def test_cors_blocks_unconfigured_origin(client: TestClient) -> None:
    """Unlisted origins do not receive CORS allow-origin headers."""
    response = client.get(
        "/api/v1/health",
        headers={"Origin": "https://untrusted.example.com"},
    )

    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


def test_settings_rejects_wildcard_cors_origin() -> None:
    """Settings rejects wildcard CORS origins when credentials are enabled."""
    with pytest.raises(ValidationError):
        Settings(CORS_ORIGINS="*")

