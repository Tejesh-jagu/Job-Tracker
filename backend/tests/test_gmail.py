"""Unit and integration tests for Gmail OAuth, encryption, sync, classification, and isolation."""

import base64
import json
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.core.encryption import decrypt_token, encrypt_token
from app.core.security import hash_token
from app.db.session import get_db
from app.main import create_app
from app.models.application import ApplicationStatus, JobApplication
from app.models.gmail import GmailConnection, GmailOAuthState, GmailSyncedEmail
from app.models.user import User
from app.services import gmail_oauth, gmail_sync
from app.services.gmail_classifier import classify_email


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


def _encode_body(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode("utf-8")).rstrip(b"=").decode("ascii")


def test_token_encryption_roundtrip_and_tamper_rejection() -> None:
    """Refresh tokens are encrypted with Fernet and reject wrong keys or tampering."""
    key_a = Fernet.generate_key().decode("utf-8")
    key_b = Fernet.generate_key().decode("utf-8")
    raw_refresh = "1//0gExampleRefreshTokenSecret"

    encrypted = encrypt_token(raw_refresh, encryption_key=key_a)
    assert encrypted != raw_refresh
    assert raw_refresh not in encrypted
    assert decrypt_token(encrypted, encryption_key=key_a) == raw_refresh

    with pytest.raises(ValueError):
        decrypt_token(encrypted, encryption_key=key_b)

    with pytest.raises(ValueError):
        decrypt_token(encrypted[:-4] + "AAAA", encryption_key=key_a)

    with pytest.raises(RuntimeError):
        encrypt_token(raw_refresh, encryption_key="")


@pytest.mark.parametrize(
    ("sender", "subject", "body", "expected_class", "expected_status"),
    [
        (
            "Stripe Careers <jobs@stripe.com>",
            "Application confirmation: Backend Engineer",
            "Thank you for applying to Stripe. We have received your application.",
            "application_confirmation",
            ApplicationStatus.RECEIVED,
        ),
        (
            "Talent Team <talent@linear.app>",
            "Update on your application",
            "Your application is currently under review by our hiring team.",
            "under_review",
            ApplicationStatus.UNDER_REVIEW,
        ),
        (
            "Recruiting <recruiting@vercel.com>",
            "Next steps for Platform Engineer",
            "Great news! You have been shortlisted and selected to move forward.",
            "shortlisting",
            ApplicationStatus.SHORTLISTED,
        ),
        (
            "Figma Recruiting <jobs@figma.com>",
            "Interview invitation - Product Engineer",
            "We would love to invite you to an interview with our engineering team.",
            "interview_invitation",
            ApplicationStatus.INTERVIEW,
        ),
        (
            "Acme People Ops <hr@acme.io>",
            "Formal offer of employment",
            "We are delighted to offer you the Senior Engineer role.",
            "offer_email",
            ApplicationStatus.SELECTED,
        ),
        (
            "Datadog Recruiting <no-reply@datadog.com>",
            "Thank you for applying to Datadog",
            "Thank you for applying. Unfortunately, we will not be moving forward with your application.",
            "rejection_email",
            ApplicationStatus.REJECTED,
        ),
    ],
)
def test_rule_based_email_classification(
    sender: str,
    subject: str,
    body: str,
    expected_class: str,
    expected_status: ApplicationStatus,
) -> None:
    """Rule-based classifier maps all 6 recruitment email types accurately."""
    result = classify_email(sender, subject, body)
    assert result.is_recruitment_email is True
    assert result.classification == expected_class
    assert result.suggested_status == expected_status


def test_non_recruitment_email_ignored() -> None:
    """General newsletters and receipts are not classified as recruitment updates."""
    result = classify_email(
        "Billing <billing@cloud.example.com>",
        "Your monthly invoice is ready",
        "Your payment of $20.00 was processed successfully.",
    )
    assert result.is_recruitment_email is False
    assert result.suggested_status is None


def test_oauth_connect_callback_state_validation_and_encryption(
    auth_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OAuth flow enforces read-only scope, CSRF, state binding, and encrypts refresh tokens."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="OAuth User",
        email="oauth@example.com",
    )

    # Without credentials configured, status reports oauth_configured=False and connect returns 503
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", None)
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", None)
    status_unconfigured = auth_client.get("/api/v1/gmail/status")
    assert status_unconfigured.status_code == 200
    assert status_unconfigured.json()["oauth_configured"] is False
    assert auth_client.post("/api/v1/gmail/connect", headers=headers).status_code == 503

    # Configure OAuth + Fernet encryption key for test
    fernet_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(settings, "GMAIL_TOKEN_ENCRYPTION_KEY", fernet_key)

    # CSRF protection enforced on /connect
    assert auth_client.post("/api/v1/gmail/connect").status_code == 403

    connect_resp = auth_client.post("/api/v1/gmail/connect", headers=headers)
    assert connect_resp.status_code == 200
    auth_url = connect_resp.json()["authorization_url"]
    parsed = urlparse(auth_url)
    query = parse_qs(parsed.query)
    assert query["scope"] == [gmail_oauth.GMAIL_READONLY_SCOPE]
    assert query["access_type"] == ["offline"]
    assert query["code_challenge_method"] == ["S256"]
    raw_state = query["state"][0]

    # Missing/mismatched state rejected
    bad_state = auth_client.get(
        "/api/v1/gmail/callback",
        params={"code": "auth-code", "state": "wrong-state"},
        follow_redirects=False,
    )
    assert bad_state.status_code == 400

    # Mock Google token exchange and Gmail profile API
    def mock_transport_handler(request: httpx.Request) -> httpx.Response:
        if str(request.url) == gmail_oauth.GOOGLE_TOKEN_URL:
            return httpx.Response(
                200,
                json={
                    "access_token": "mock-access-token",
                    "refresh_token": "mock-refresh-token-xyz",
                    "scope": gmail_oauth.GMAIL_READONLY_SCOPE,
                    "token_type": "Bearer",
                },
            )
        if str(request.url) == gmail_oauth.GMAIL_PROFILE_URL:
            return httpx.Response(
                200,
                json={"emailAddress": "oauth.user@gmail.com", "historyId": "1001"},
            )
        return httpx.Response(404)

    transport = httpx.MockTransport(mock_transport_handler)
    orig_client = httpx.Client

    def patched_httpx_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_client(*args, **kwargs)

    monkeypatch.setattr(gmail_oauth.httpx, "Client", patched_httpx_client)

    callback_resp = auth_client.get(
        "/api/v1/gmail/callback",
        params={"code": "valid-auth-code", "state": raw_state},
        follow_redirects=False,
    )
    assert callback_resp.status_code == 302
    assert callback_resp.headers["location"].endswith("/gmail?connected=true")

    # Verify stored refresh token is encrypted in DB
    user = db_session.scalar(select(User).where(User.email == "oauth@example.com"))
    assert user is not None
    conn = db_session.scalar(select(GmailConnection).where(GmailConnection.user_id == user.id))
    assert conn is not None
    assert conn.gmail_email == "oauth.user@gmail.com"
    assert conn.encrypted_refresh_token != "mock-refresh-token-xyz"
    assert decrypt_token(conn.encrypted_refresh_token) == "mock-refresh-token-xyz"
    assert conn.last_history_id == "1001"

    # Replaying the single-use state fails
    auth_client.cookies.set(settings.GMAIL_OAUTH_STATE_COOKIE_NAME, raw_state)
    replay_resp = auth_client.get(
        "/api/v1/gmail/callback",
        params={"code": "valid-auth-code", "state": raw_state},
        follow_redirects=False,
    )
    assert replay_resp.status_code == 400

    # Expired state is also rejected
    connect_2 = auth_client.post("/api/v1/gmail/connect", headers=headers)
    state_2 = parse_qs(urlparse(connect_2.json()["authorization_url"]).query)["state"][0]
    state_row = db_session.scalar(
        select(GmailOAuthState).where(GmailOAuthState.state_hash == hash_token(state_2))
    )
    assert state_row is not None
    state_row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    expired_resp = auth_client.get(
        "/api/v1/gmail/callback",
        params={"code": "valid-auth-code", "state": state_2},
        follow_redirects=False,
    )
    assert expired_resp.status_code == 400


def test_sync_matching_deduplication_confirm_dismiss_and_disconnect(
    auth_client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sync classifies, matches, deduplicates, never auto-overwrites, and disconnect deletes data."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Sync User",
        email="sync@example.com",
    )

    fernet_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_ID", "test-client-id")
    monkeypatch.setattr(settings, "GOOGLE_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setattr(settings, "GMAIL_TOKEN_ENCRYPTION_KEY", fernet_key)

    # Create two applications for the user
    app_interview_resp = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Stripe",
            "job_title": "Backend Engineer",
            "status": "Applied",
        },
    )
    assert app_interview_resp.status_code == 201
    stripe_app_id = app_interview_resp.json()["id"]

    app_dismiss_resp = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Linear",
            "job_title": "Platform Engineer",
            "status": "Applied",
        },
    )
    assert app_dismiss_resp.status_code == 201
    linear_app_id = app_dismiss_resp.json()["id"]

    user = db_session.scalar(select(User).where(User.email == "sync@example.com"))
    assert user is not None

    # Insert connected GmailConnection with encrypted refresh token
    conn = GmailConnection(
        user_id=user.id,
        gmail_email="sync@gmail.com",
        encrypted_refresh_token=encrypt_token("mock-refresh-token"),
        scopes=gmail_oauth.GMAIL_READONLY_SCOPE,
        status="connected",
        last_history_id=None,
    )
    db_session.add(conn)
    db_session.commit()

    sync_round = {"count": 0}
    messages_db = {
        "msg-1": {
            "id": "msg-1",
            "threadId": "thr-1",
            "historyId": "2001",
            "snippet": "Invite you to an interview",
            "internalDate": "1765350000000",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "Stripe Recruiting <jobs@stripe.com>"},
                    {"name": "Subject", "value": "Interview invitation for Backend Engineer"},
                ],
                "body": {
                    "data": _encode_body(
                        "Hi Sync User, we would like to invite you to an interview for the Backend Engineer role at Stripe."
                    )
                },
            },
        },
        "msg-2": {
            "id": "msg-2",
            "threadId": "thr-2",
            "historyId": "2002",
            "snippet": "Your application is under review",
            "internalDate": "1765353600000",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "Linear Careers <talent@linear.app>"},
                    {"name": "Subject", "value": "Platform Engineer at Linear - Under review"},
                ],
                "body": {
                    "data": _encode_body(
                        "Thanks for applying to Linear for Platform Engineer. Your application is currently under review."
                    )
                },
            },
        },
        "msg-3": {
            "id": "msg-3",
            "threadId": "thr-3",
            "historyId": "2003",
            "snippet": "Weekly newsletter",
            "internalDate": "1765357200000",
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "News <news@example.com>"},
                    {"name": "Subject", "value": "Weekly tech digest"},
                ],
                "body": {"data": _encode_body("Top tech articles this week.")},
            },
        },
    }

    def mock_gmail_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == gmail_oauth.GOOGLE_TOKEN_URL:
            return httpx.Response(200, json={"access_token": "fresh-access-token"})
        if url == gmail_oauth.GMAIL_PROFILE_URL:
            return httpx.Response(200, json={"emailAddress": "sync@gmail.com", "historyId": "2003"})
        if url.startswith(gmail_sync.GMAIL_MESSAGES_URL) and "?" in url and "/msg-" not in url:
            return httpx.Response(
                200,
                json={"messages": [{"id": "msg-1"}, {"id": "msg-2"}, {"id": "msg-3"}]},
            )
        if url.startswith(gmail_sync.GMAIL_HISTORY_URL):
            # Second incremental sync returns msg-1 (duplicate) + msg-2 (duplicate)
            return httpx.Response(
                200,
                json={
                    "historyId": "2004",
                    "history": [
                        {
                            "messagesAdded": [
                                {"message": {"id": "msg-1"}},
                                {"message": {"id": "msg-2"}},
                            ]
                        }
                    ],
                },
            )
        for msg_id, msg_payload in messages_db.items():
            if f"/messages/{msg_id}" in url:
                return httpx.Response(200, json=msg_payload)
        if url.startswith(gmail_oauth.GOOGLE_REVOKE_URL):
            return httpx.Response(200)
        return httpx.Response(404)

    transport = httpx.MockTransport(mock_gmail_handler)
    orig_client = httpx.Client

    def patched_client(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_client(*args, **kwargs)

    monkeypatch.setattr(gmail_sync.httpx, "Client", patched_client)
    monkeypatch.setattr(gmail_oauth.httpx, "Client", patched_client)

    # First sync (initial)
    sync_1 = auth_client.post("/api/v1/gmail/sync", headers=headers)
    assert sync_1.status_code == 200
    assert sync_1.json()["fetched_messages"] == 3
    assert sync_1.json()["recruitment_detected"] == 2
    assert sync_1.json()["suggestions_created"] == 2
    assert sync_1.json()["skipped_duplicates"] == 0

    # CRITICAL: Applications remain "Applied" — NEVER auto-overwritten!
    assert auth_client.get(f"/api/v1/applications/{stripe_app_id}").json()["status"] == "Applied"
    assert auth_client.get(f"/api/v1/applications/{linear_app_id}").json()["status"] == "Applied"

    # Second sync (incremental using historyId) prevents duplicate processing
    sync_round["count"] += 1
    sync_2 = auth_client.post("/api/v1/gmail/sync", headers=headers)
    assert sync_2.status_code == 200
    assert sync_2.json()["fetched_messages"] == 0
    assert sync_2.json()["skipped_duplicates"] == 2
    assert sync_2.json()["suggestions_created"] == 0

    # Review pending suggestions
    suggestions = auth_client.get("/api/v1/gmail/suggestions?review_status=pending").json()
    assert len(suggestions) == 2
    stripe_sug = next(s for s in suggestions if s["matched_application_id"] == stripe_app_id)
    linear_sug = next(s for s in suggestions if s["matched_application_id"] == linear_app_id)

    assert stripe_sug["suggested_status"] == "Interview"
    assert stripe_sug["match_confidence"] == "high"
    assert linear_sug["suggested_status"] == "Under Review"

    # Confirm Stripe suggestion -> updates status & appends status history
    confirm_resp = auth_client.post(
        f"/api/v1/gmail/suggestions/{stripe_sug['id']}/confirm",
        headers=headers,
        json={},
    )
    assert confirm_resp.status_code == 200
    assert confirm_resp.json()["review_status"] == "confirmed"

    stripe_detail = auth_client.get(f"/api/v1/applications/{stripe_app_id}").json()
    assert stripe_detail["status"] == "Interview"
    assert stripe_detail["status_history"][0]["to_status"] == "Interview"
    assert "Confirmed from Gmail" in stripe_detail["status_history"][0]["note"]

    # Dismiss Linear suggestion -> application status stays "Applied"
    dismiss_resp = auth_client.post(
        f"/api/v1/gmail/suggestions/{linear_sug['id']}/dismiss",
        headers=headers,
    )
    assert dismiss_resp.status_code == 200
    assert dismiss_resp.json()["review_status"] == "dismissed"
    assert auth_client.get(f"/api/v1/applications/{linear_app_id}").json()["status"] == "Applied"

    # Disconnect Gmail and verify all synced email data is deleted
    disc_resp = auth_client.post("/api/v1/gmail/disconnect", headers=headers)
    assert disc_resp.status_code == 200
    assert disc_resp.json()["deleted_emails_count"] == 3

    status_after = auth_client.get("/api/v1/gmail/status").json()
    assert status_after["connected"] is False
    assert status_after["total_synced_emails"] == 0
    assert db_session.scalar(select(GmailConnection).where(GmailConnection.user_id == user.id)) is None
    assert db_session.scalar(select(GmailSyncedEmail).where(GmailSyncedEmail.user_id == user.id)) is None


def test_gmail_multi_user_isolation(
    db_session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """User B cannot view, confirm, or dismiss User A's Gmail suggestions or connection."""
    fernet_key = Fernet.generate_key().decode("utf-8")
    monkeypatch.setattr(settings, "GMAIL_TOKEN_ENCRYPTION_KEY", fernet_key)

    app = create_app()

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client_a, TestClient(app) as client_b:
        assert client_a.get("/api/v1/gmail/status").status_code == 401

        headers_a = _register_and_get_csrf(
            client_a,
            full_name="Gmail Alpha",
            email="galpha@example.com",
        )
        headers_b = _register_and_get_csrf(
            client_b,
            full_name="Gmail Beta",
            email="gbeta@example.com",
        )

        # Seed a connection and synced email suggestion strictly for User A
        with db_session_factory() as db:
            user_a = db.scalar(select(User).where(User.email == "galpha@example.com"))
            assert user_a is not None
            conn_a = GmailConnection(
                user_id=user_a.id,
                gmail_email="alpha@gmail.com",
                encrypted_refresh_token=encrypt_token("alpha-token"),
                scopes=gmail_oauth.GMAIL_READONLY_SCOPE,
                status="connected",
            )
            db.add(conn_a)
            db.flush()

            email_a = GmailSyncedEmail(
                user_id=user_a.id,
                connection_id=conn_a.id,
                gmail_message_id="alpha-msg-1",
                sender="Recruiter <jobs@acme.com>",
                subject="Interview invitation",
                snippet="Invite you to an interview",
                received_at=datetime.now(UTC),
                is_recruitment_email=True,
                classification="interview_invitation",
                suggested_status=ApplicationStatus.INTERVIEW,
                review_status="pending",
            )
            db.add(email_a)
            db.commit()
            email_a_id = str(email_a.id)

        assert client_a.get("/api/v1/gmail/status").json()["connected"] is True
        assert client_b.get("/api/v1/gmail/status").json()["connected"] is False
        assert client_b.get("/api/v1/gmail/suggestions").json() == []

        assert (
            client_b.post(
                f"/api/v1/gmail/suggestions/{email_a_id}/confirm",
                headers=headers_b,
                json={},
            ).status_code
            == 404
        )
        assert (
            client_b.post(
                f"/api/v1/gmail/suggestions/{email_a_id}/dismiss",
                headers=headers_b,
            ).status_code
            == 404
        )

        # Confirm User A's suggestion is still pending
        pending_a = client_a.get("/api/v1/gmail/suggestions").json()
        assert len(pending_a) == 1
        assert pending_a[0]["review_status"] == "pending"

        # Verify CSRF required on User A's disconnect
        assert client_a.post("/api/v1/gmail/disconnect").status_code == 403
        assert client_a.post("/api/v1/gmail/disconnect", headers=headers_a).status_code == 200

    app.dependency_overrides.clear()

