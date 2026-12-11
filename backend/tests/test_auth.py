"""Tests for multi-user authentication, Argon2 hashing, sessions, cookies, and CSRF."""

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, settings
from app.core.security import hash_token, verify_password
from app.db.session import get_db
from app.main import create_app
from app.models.session import UserSession
from app.models.user import User


def _get_csrf_headers(client: TestClient) -> dict[str, str]:
    """Fetch a CSRF token and return the header dictionary for mutating requests."""
    response = client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    token = response.json()["csrf_token"]
    return {settings.CSRF_HEADER_NAME: token}


def test_register_creates_user_argon2_hash_and_db_session(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Registration hashes passwords with Argon2, stores DB session, and sets secure cookies."""
    headers = _get_csrf_headers(auth_client)

    response = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "  Ada   Lovelace ",
            "email": "Ada.Lovelace@Example.COM",
            "password": "Password123",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["user"]["full_name"] == "Ada Lovelace"
    assert payload["user"]["email"] == "ada.lovelace@example.com"
    assert payload["user"]["is_active"] is True
    assert "hashed_password" not in payload["user"]
    assert payload["csrf_token"]

    set_cookie_headers = response.headers.get_list("set-cookie")
    session_cookie_header = next(
        header for header in set_cookie_headers if header.startswith(f"{settings.SESSION_COOKIE_NAME}=")
    )
    assert "HttpOnly" in session_cookie_header
    assert "SameSite=lax" in session_cookie_header

    user = db_session.scalar(select(User).where(User.email == "ada.lovelace@example.com"))
    assert user is not None
    assert user.hashed_password.startswith("$argon2")
    assert verify_password("Password123", user.hashed_password)

    raw_cookie = auth_client.cookies.get(settings.SESSION_COOKIE_NAME)
    assert raw_cookie is not None
    db_sess = db_session.scalar(select(UserSession).where(UserSession.user_id == user.id))
    assert db_sess is not None
    assert db_sess.token_hash == hash_token(raw_cookie)
    assert db_sess.token_hash != raw_cookie
    assert db_sess.revoked_at is None


def test_register_prevents_duplicate_email_case_insensitive(
    auth_client: TestClient,
) -> None:
    """Duplicate email registration fails with 409 Conflict regardless of casing."""
    headers = _get_csrf_headers(auth_client)
    first = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Jane Doe",
            "email": "jane@example.com",
            "password": "Password123",
        },
    )
    assert first.status_code == 201

    headers = _get_csrf_headers(auth_client)
    duplicate = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Jane Duplicate",
            "email": "JANE@EXAMPLE.COM",
            "password": "Password456",
        },
    )
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "An account with this email already exists."


def test_register_validation_errors(auth_client: TestClient) -> None:
    """Invalid registration inputs return 422 validation errors."""
    headers = _get_csrf_headers(auth_client)
    response = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "A",
            "email": "not-an-email",
            "password": "short",
        },
    )
    assert response.status_code == 422
    fields = {err["loc"][-1] for err in response.json()["detail"]}
    assert {"full_name", "email", "password"}.issubset(fields)

    weak_pw = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Valid Name",
            "email": "valid@example.com",
            "password": "onlyletters",
        },
    )
    assert weak_pw.status_code == 422


def test_login_logout_and_current_user_lifecycle(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """User can register, log out, log back in, and fetch /auth/me from DB session."""
    headers = _get_csrf_headers(auth_client)
    reg = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Grace Hopper",
            "email": "grace@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201
    csrf_token = reg.json()["csrf_token"]

    me_resp = auth_client.get("/api/v1/auth/me")
    assert me_resp.status_code == 200
    assert me_resp.json()["user"]["email"] == "grace@example.com"

    old_cookie = auth_client.cookies.get(settings.SESSION_COOKIE_NAME)
    assert old_cookie is not None

    logout_resp = auth_client.post(
        "/api/v1/auth/logout",
        headers={settings.CSRF_HEADER_NAME: csrf_token},
    )
    assert logout_resp.status_code == 200
    assert logout_resp.json()["message"] == "Logged out successfully."

    revoked = db_session.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(old_cookie))
    )
    assert revoked is not None
    assert revoked.revoked_at is not None

    after_logout_me = auth_client.get("/api/v1/auth/me")
    assert after_logout_me.status_code == 401

    # Even replaying the old cookie manually must fail once revoked
    auth_client.cookies.set(settings.SESSION_COOKIE_NAME, old_cookie)
    replay_me = auth_client.get("/api/v1/auth/me")
    assert replay_me.status_code == 401

    # Fresh login succeeds
    auth_client.cookies.clear()
    login_headers = _get_csrf_headers(auth_client)
    login_resp = auth_client.post(
        "/api/v1/auth/login",
        headers=login_headers,
        json={"email": "GRACE@example.com", "password": "Password123"},
    )
    assert login_resp.status_code == 200
    assert login_resp.json()["user"]["email"] == "grace@example.com"

    me_after_login = auth_client.get("/api/v1/auth/me")
    assert me_after_login.status_code == 200
    assert me_after_login.json()["user"]["full_name"] == "Grace Hopper"


def test_login_rejects_invalid_credentials_and_inactive_users(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Wrong passwords return 401 and deactivated accounts return 403."""
    headers = _get_csrf_headers(auth_client)
    reg = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Inactive User",
            "email": "inactive@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201
    auth_client.cookies.clear()

    headers = _get_csrf_headers(auth_client)
    wrong_pw = auth_client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "inactive@example.com", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = auth_client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "nobody@example.com", "password": "Password123"},
    )
    assert unknown_email.status_code == 401

    user = db_session.scalar(select(User).where(User.email == "inactive@example.com"))
    assert user is not None
    user.is_active = False
    db_session.commit()

    deactivated = auth_client.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": "inactive@example.com", "password": "Password123"},
    )
    assert deactivated.status_code == 403


def test_expired_session_is_rejected(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Expired sessions stored in DB cannot access authenticated endpoints."""
    headers = _get_csrf_headers(auth_client)
    reg = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "Expired User",
            "email": "expired@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201

    raw_cookie = auth_client.cookies.get(settings.SESSION_COOKIE_NAME)
    assert raw_cookie is not None
    db_sess = db_session.scalar(
        select(UserSession).where(UserSession.token_hash == hash_token(raw_cookie))
    )
    assert db_sess is not None
    db_sess.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db_session.commit()

    response = auth_client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_csrf_protection_enforced_on_state_changing_requests(
    auth_client: TestClient,
) -> None:
    """Mutating requests without matching CSRF header & cookie are rejected with 403."""
    missing_csrf = auth_client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "No CSRF",
            "email": "nocsrf@example.com",
            "password": "Password123",
        },
    )
    assert missing_csrf.status_code == 403

    headers = _get_csrf_headers(auth_client)
    mismatched_csrf = auth_client.post(
        "/api/v1/auth/register",
        headers={settings.CSRF_HEADER_NAME: "wrong-token"},
        json={
            "full_name": "Wrong CSRF",
            "email": "wrongcsrf@example.com",
            "password": "Password123",
        },
    )
    assert mismatched_csrf.status_code == 403

    reg = auth_client.post(
        "/api/v1/auth/register",
        headers=headers,
        json={
            "full_name": "CSRF User",
            "email": "csrf@example.com",
            "password": "Password123",
        },
    )
    assert reg.status_code == 201

    # Forging a mismatched cookie+header pair against an active session must fail
    auth_client.cookies.set(settings.CSRF_COOKIE_NAME, "forged-cookie-token")
    bad_logout = auth_client.post(
        "/api/v1/auth/logout",
        headers={settings.CSRF_HEADER_NAME: "forged-cookie-token"},
    )
    assert bad_logout.status_code == 403


def test_multi_user_session_isolation(
    db_session_factory: sessionmaker[Session],
) -> None:
    """Separate user sessions resolve strictly to their own authenticated user."""
    app = create_app()

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client_a, TestClient(app) as client_b:
        headers_a = _get_csrf_headers(client_a)
        res_a = client_a.post(
            "/api/v1/auth/register",
            headers=headers_a,
            json={
                "full_name": "User Alpha",
                "email": "alpha@example.com",
                "password": "Password123",
            },
        )
        assert res_a.status_code == 201

        headers_b = _get_csrf_headers(client_b)
        res_b = client_b.post(
            "/api/v1/auth/register",
            headers=headers_b,
            json={
                "full_name": "User Beta",
                "email": "beta@example.com",
                "password": "Password123",
            },
        )
        assert res_b.status_code == 201

        # Supplying another user_id via query/header has zero effect on /auth/me
        me_a = client_a.get(
            f"/api/v1/auth/me?user_id={res_b.json()['user']['id']}",
            headers={"X-User-Id": res_b.json()["user"]["id"]},
        )
        me_b = client_b.get("/api/v1/auth/me")

        assert me_a.status_code == 200
        assert me_b.status_code == 200
        assert me_a.json()["user"]["email"] == "alpha@example.com"
        assert me_b.json()["user"]["email"] == "beta@example.com"

    app.dependency_overrides.clear()


def test_cookie_secure_flag_enabled_in_production() -> None:
    """Cookies default to Secure=True in production/staging and False in development."""
    dev_settings = Settings(ENVIRONMENT="development")
    prod_settings = Settings(ENVIRONMENT="production")
    staging_settings = Settings(ENVIRONMENT="staging")

    assert dev_settings.is_cookie_secure is False
    assert prod_settings.is_cookie_secure is True
    assert staging_settings.is_cookie_secure is True

