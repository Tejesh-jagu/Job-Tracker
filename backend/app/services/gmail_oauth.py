"""Google OAuth 2.0 authorization, PKCE, state verification, and token exchange."""

import base64
import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.encryption import encrypt_token, get_fernet
from app.core.security import constant_time_equals, generate_token, hash_token
from app.models.gmail import GmailConnection, GmailOAuthState
from app.models.session import UserSession
from app.models.user import User
from app.repositories.gmail import GmailRepository

GMAIL_READONLY_SCOPE = "https://www.googleapis.com/auth/gmail.readonly"
GOOGLE_AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
GOOGLE_REVOKE_URL = "https://oauth2.googleapis.com/revoke"
GMAIL_PROFILE_URL = "https://gmail.googleapis.com/gmail/v1/users/me/profile"


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _pkce_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def set_oauth_state_cookie(response: Response, raw_state: str) -> None:
    """Bind the OAuth state parameter to a short-lived HTTP-only browser cookie."""
    response.set_cookie(
        key=settings.GMAIL_OAUTH_STATE_COOKIE_NAME,
        value=raw_state,
        max_age=settings.GMAIL_OAUTH_STATE_EXPIRE_MINUTES * 60,
        path="/",
        httponly=True,
        secure=settings.is_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )


def clear_oauth_state_cookie(response: Response) -> None:
    """Clear the temporary OAuth state cookie after callback completion."""
    response.delete_cookie(
        key=settings.GMAIL_OAUTH_STATE_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.is_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )


def create_oauth_authorization(
    db: Session,
    user: User,
    session: UserSession,
) -> tuple[str, str]:
    """Generate a Google OAuth 2.0 URL with read-only scope, PKCE, and single-use state."""
    if not settings.is_gmail_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth credentials are not configured on the server.",
        )

    try:
        get_fernet()
    except (RuntimeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    raw_state = generate_token()
    code_verifier = secrets.token_urlsafe(48)
    expires_at = _utc_now() + timedelta(minutes=settings.GMAIL_OAUTH_STATE_EXPIRE_MINUTES)

    state_row = GmailOAuthState(
        user_id=user.id,
        session_id=session.id,
        state_hash=hash_token(raw_state),
        code_verifier=code_verifier,
        expires_at=expires_at,
    )
    GmailRepository.create_oauth_state(db, state_row)

    params = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "redirect_uri": settings.GOOGLE_REDIRECT_URI,
        "response_type": "code",
        "scope": GMAIL_READONLY_SCOPE,
        "state": raw_state,
        "code_challenge": _pkce_challenge(code_verifier),
        "code_challenge_method": "S256",
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
    }
    return f"{GOOGLE_AUTH_URL}?{urlencode(params)}", raw_state


def _validate_and_consume_oauth_state(
    db: Session,
    user: User,
    session: UserSession,
    *,
    state_param: str | None,
    cookie_state: str | None,
) -> GmailOAuthState:
    if (
        not state_param
        or not cookie_state
        or not constant_time_equals(state_param, cookie_state)
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid OAuth state or CSRF cookie.",
        )

    state_row = GmailRepository.get_oauth_state_by_hash(
        db,
        user.id,
        session.id,
        hash_token(state_param),
    )
    if state_row is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OAuth state was not found for the current session.",
        )

    if state_row.used_at is not None or _ensure_utc(state_row.expires_at) <= _utc_now():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OAuth state has expired or has already been used.",
        )

    state_row.used_at = _utc_now()
    return GmailRepository.save_oauth_state(db, state_row)


def exchange_code_and_connect(
    db: Session,
    user: User,
    session: UserSession,
    *,
    state_param: str | None,
    code: str | None,
    cookie_state: str | None,
    http_client: httpx.Client | None = None,
) -> GmailConnection:
    """Validate OAuth state, exchange authorization code, and store encrypted refresh token."""
    if not settings.is_gmail_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth credentials are not configured on the server.",
        )

    state_row = _validate_and_consume_oauth_state(
        db,
        user,
        session,
        state_param=state_param,
        cookie_state=cookie_state,
    )

    if not code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing authorization code from Google.",
        )

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=15.0)
    try:
        token_resp = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "code": code,
                "code_verifier": state_row.code_verifier,
                "grant_type": "authorization_code",
                "redirect_uri": settings.GOOGLE_REDIRECT_URI,
            },
        )
        if token_resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to exchange authorization code with Google.",
            )

        token_data = token_resp.json()
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        granted_scope = token_data.get("scope", GMAIL_READONLY_SCOPE)

        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Google token response did not include an access token.",
            )

        if GMAIL_READONLY_SCOPE not in granted_scope.split():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Required read-only Gmail permission was not granted.",
            )

        profile_resp = client.get(
            GMAIL_PROFILE_URL,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        gmail_email: str | None = None
        history_id: str | None = None
        if profile_resp.status_code == 200:
            profile_data = profile_resp.json()
            gmail_email = profile_data.get("emailAddress")
            history_id = (
                str(profile_data["historyId"]) if profile_data.get("historyId") else None
            )

        existing = GmailRepository.get_connection_by_user(db, user.id)
        if refresh_token:
            encrypted_refresh = encrypt_token(refresh_token)
        elif existing is not None:
            encrypted_refresh = existing.encrypted_refresh_token
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Google did not return a refresh token. Please reconnect and grant consent.",
            )

        now = _utc_now()
        if existing is None:
            connection = GmailConnection(
                user_id=user.id,
                gmail_email=gmail_email,
                encrypted_refresh_token=encrypted_refresh,
                scopes=GMAIL_READONLY_SCOPE,
                status="connected",
                last_history_id=history_id,
                next_sync_at=now,
                last_sync_error=None,
            )
        else:
            existing.gmail_email = gmail_email or existing.gmail_email
            existing.encrypted_refresh_token = encrypted_refresh
            existing.scopes = GMAIL_READONLY_SCOPE
            existing.status = "connected"
            existing.last_history_id = history_id or existing.last_history_id
            existing.next_sync_at = now
            existing.last_sync_error = None
            connection = existing

        return GmailRepository.save_connection(db, connection)
    finally:
        if owns_client:
            client.close()


def refresh_access_token(
    encrypted_refresh_token: str,
    *,
    http_client: httpx.Client | None = None,
) -> str:
    """Decrypt stored refresh token and obtain a fresh short-lived Google access token."""
    if not settings.is_gmail_oauth_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Google OAuth credentials are not configured on the server.",
        )

    from app.core.encryption import decrypt_token

    raw_refresh_token = decrypt_token(encrypted_refresh_token)
    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=15.0)
    try:
        response = client.post(
            GOOGLE_TOKEN_URL,
            data={
                "client_id": settings.GOOGLE_CLIENT_ID,
                "client_secret": settings.GOOGLE_CLIENT_SECRET,
                "refresh_token": raw_refresh_token,
                "grant_type": "refresh_token",
            },
        )
        if response.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Unable to refresh Gmail access token. Please reconnect Gmail.",
            )
        access_token = response.json().get("access_token")
        if not access_token:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Google refresh response did not include an access token.",
            )
        return str(access_token)
    finally:
        if owns_client:
            client.close()


def revoke_refresh_token_best_effort(
    encrypted_refresh_token: str,
    *,
    http_client: httpx.Client | None = None,
) -> None:
    """Best-effort revocation of the stored refresh token with Google."""
    from app.core.encryption import decrypt_token

    try:
        raw_refresh_token = decrypt_token(encrypted_refresh_token)
    except ValueError:
        return

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=10.0)
    try:
        client.post(GOOGLE_REVOKE_URL, params={"token": raw_refresh_token})
    except httpx.HTTPError:
        pass
    finally:
        if owns_client:
            client.close()

