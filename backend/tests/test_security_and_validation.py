"""QA security, validation, error handling, and scheduler verification tests."""

from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.encryption import encrypt_token
from app.db.session import get_db
from app.models.gmail import GmailConnection
from app.models.reminder import ApplicationReminder
from app.models.user import User
from app.services import gmail_oauth, reminder_scheduler
from sqlalchemy import select


def _register_and_get_csrf(
    client: TestClient,
    *,
    full_name: str,
    email: str,
    password: str = "Password123",
) -> dict[str, str]:
    csrf_resp = client.get("/api/v1/auth/csrf")
    assert csrf_resp.status_code == 200
    pre_csrf = csrf_resp.json()["csrf_token"]

    reg = client.post(
        "/api/v1/auth/register",
        headers={settings.CSRF_HEADER_NAME: pre_csrf},
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    return {settings.CSRF_HEADER_NAME: reg.json()["csrf_token"]}


def test_security_headers_present_on_responses(client: TestClient) -> None:
    """API responses include baseline browser hardening headers."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.headers.get("x-content-type-options") == "nosniff"
    assert response.headers.get("x-frame-options") == "DENY"
    assert response.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in (response.headers.get("permissions-policy") or "")


def test_health_db_failure_does_not_leak_connection_string(
    client: TestClient,
    mock_db_session: MagicMock,
) -> None:
    """Database errors on /health/db return 503 without exposing credentials or URLs."""
    mock_db_session.execute.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("FATAL: password authentication failed for postgresql://secret:pass@db"),
    )
    client.app.dependency_overrides[get_db] = lambda: mock_db_session

    response = client.get("/api/v1/health/db")
    assert response.status_code == 503
    text = response.text
    assert "secret" not in text
    assert "postgresql://" not in text
    assert "FATAL" not in text


def test_sqlalchemy_error_returns_503_with_cors_headers(
    client: TestClient,
    mock_db_session: MagicMock,
) -> None:
    """Database OperationalError during auth routes returns 503 with CORS headers intact."""
    mock_db_session.scalar.side_effect = OperationalError(
        "SELECT 1",
        {},
        Exception("FATAL: password authentication failed"),
    )
    client.app.dependency_overrides[get_db] = lambda: mock_db_session

    csrf_resp = client.get("/api/v1/auth/csrf")
    csrf_token = csrf_resp.json()["csrf_token"]

    resp = client.post(
        "/api/v1/auth/register",
        headers={
            "Origin": "http://localhost:5173",
            settings.CSRF_HEADER_NAME: csrf_token,
        },
        json={
            "full_name": "Ada Lovelace",
            "email": "ada@example.com",
            "password": "Password123",
        },
    )
    assert resp.status_code == 503
    assert resp.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert "password authentication failed" not in resp.text
    assert "Database connection unavailable" in resp.json()["detail"]


def test_patch_endpoints_reject_explicit_null_for_non_nullable_columns(
    auth_client: TestClient,
) -> None:
    """PATCH requests passing explicit null for NOT NULL fields return 422, never 500."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="QA Validator",
        email="qa@example.com",
    )

    comp = auth_client.post(
        "/api/v1/companies",
        headers=headers,
        json={"name": "Acme"},
    ).json()
    app_data = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={"company_id": comp["id"], "job_title": "QA Engineer"},
    ).json()

    due = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    rem = auth_client.post(
        "/api/v1/reminders",
        headers=headers,
        json={"application_id": app_data["id"], "title": "Check in", "due_at": due},
    ).json()
    iv = auth_client.post(
        "/api/v1/reminders/interviews",
        headers=headers,
        json={"application_id": app_data["id"], "round_name": "Screen", "scheduled_at": due},
    ).json()

    assert (
        auth_client.patch(
            f"/api/v1/companies/{comp['id']}",
            headers=headers,
            json={"name": None},
        ).status_code
        == 422
    )
    for bad_payload in (
        {"status": None},
        {"job_type": None},
        {"work_mode": None},
        {"applied_at": None},
        {"currency": None},
        {"job_title": None},
        {"company_id": None},
    ):
        resp = auth_client.patch(
            f"/api/v1/applications/{app_data['id']}",
            headers=headers,
            json=bad_payload,
        )
        assert resp.status_code == 422

    for bad_rem in ({"title": None}, {"due_at": None}, {"status": None}, {"reminder_type": None}):
        assert (
            auth_client.patch(
                f"/api/v1/reminders/{rem['id']}",
                headers=headers,
                json=bad_rem,
            ).status_code
            == 422
        )

    for bad_iv in ({"round_name": None}, {"scheduled_at": None}, {"status": None}):
        assert (
            auth_client.patch(
                f"/api/v1/reminders/interviews/{iv['id']}",
                headers=headers,
                json=bad_iv,
            ).status_code
            == 422
        )


def test_dangerous_uri_schemes_rejected_on_interviews_and_applications(
    auth_client: TestClient,
) -> None:
    """javascript:, data:, and vbscript: URIs are rejected with 422."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="XSS Guard",
        email="xss@example.com",
    )

    app_data = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={"company_name": "SafeCo", "job_title": "Engineer"},
    ).json()

    due = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    bad_iv = auth_client.post(
        "/api/v1/reminders/interviews",
        headers=headers,
        json={
            "application_id": app_data["id"],
            "round_name": "Call",
            "scheduled_at": due,
            "location_or_url": "javascript:alert(document.cookie)",
        },
    )
    assert bad_iv.status_code == 422

    bad_app = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "SafeCo",
            "job_title": "Engineer 2",
            "job_url": "data:text/html,<script>alert(1)</script>",
        },
    )
    assert bad_app.status_code == 422


def test_gmail_sync_handles_invalid_encryption_key_without_crashing(
    auth_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """If encryption key rotates or is invalid, sync returns 503 safely and hides key/token."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Key User",
        email="keyuser@example.com",
    )
    key_1 = Fernet.generate_key().decode("utf-8")
    key_2 = Fernet.generate_key().decode("utf-8")

    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "client-id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "client-secret")
    monkeypatch.setattr(settings, "GMAIL_TOKEN_ENCRYPTION_KEY", key_1)

    user = db_session.scalar(select(User).where(User.email == "keyuser@example.com"))
    assert user is not None
    db_session.add(
        GmailConnection(
            user_id=user.id,
            gmail_email="keyuser@gmail.com",
            encrypted_refresh_token=encrypt_token("super-secret-refresh-token"),
            scopes=gmail_oauth.GMAIL_READONLY_SCOPE,
            status="connected",
        )
    )
    db_session.commit()

    # Rotate key to key_2 -> decryption fails safely
    monkeypatch.setattr(settings, "GMAIL_TOKEN_ENCRYPTION_KEY", key_2)
    resp = auth_client.post("/api/v1/gmail/sync", headers=headers)
    assert resp.status_code == 503
    assert "super-secret-refresh-token" not in resp.text
    assert key_1 not in resp.text
    assert key_2 not in resp.text

    status_resp = auth_client.get("/api/v1/gmail/status")
    assert status_resp.status_code == 200
    assert "encrypted_refresh_token" not in status_resp.json()


def test_scheduled_reminder_job_marks_overdue_items(
    auth_client: TestClient,
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Scheduled background job transitions pending due reminders to overdue."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Scheduler User",
        email="sched@example.com",
    )
    app_data = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={"company_name": "SchedCo", "job_title": "SRE"},
    ).json()

    future_due = (datetime.now(UTC) + timedelta(minutes=30)).isoformat()
    rem = auth_client.post(
        "/api/v1/reminders",
        headers=headers,
        json={"application_id": app_data["id"], "title": "Ping HR", "due_at": future_due},
    ).json()
    assert rem["status"] == "pending"

    monkeypatch.setattr(reminder_scheduler, "SessionLocal", db_session_factory)
    # Run job simulating 1 hour later
    updated = reminder_scheduler.run_due_reminder_checks(
        now=datetime.now(UTC) + timedelta(hours=1)
    )
    assert updated == 1

    with db_session_factory() as db:
        row = db.scalar(select(ApplicationReminder))
        assert row is not None
        assert row.status == "overdue"
        assert row.last_checked_at is not None

