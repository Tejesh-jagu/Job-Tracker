"""Authentication, server-side session, and cookie management services."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.core.security import (
    generate_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.session import UserSession
from app.models.user import User
from app.schemas.auth import LoginRequest, RegisterRequest


@dataclass
class AuthContext:
    """Validated user and active server-side session resolved from the request cookie."""

    user: User
    session: UserSession


def utc_now() -> datetime:
    """Return the current timezone-aware UTC datetime."""
    return datetime.now(UTC)


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite tests) to UTC-aware datetimes."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def set_csrf_cookie(response: Response, csrf_token: str) -> None:
    """Set the readable double-submit CSRF cookie."""
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=csrf_token,
        max_age=settings.SESSION_EXPIRE_DAYS * 86400,
        path="/",
        httponly=False,
        secure=settings.is_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )


def set_auth_cookies(response: Response, raw_session_token: str, csrf_token: str) -> None:
    """Set the HTTP-only session cookie and CSRF cookie."""
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_session_token,
        max_age=settings.SESSION_EXPIRE_DAYS * 86400,
        path="/",
        httponly=True,
        secure=settings.is_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    set_csrf_cookie(response, csrf_token)


def clear_auth_cookies(response: Response) -> None:
    """Expire both session and CSRF cookies on logout."""
    response.delete_cookie(
        key=settings.SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        secure=settings.is_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )
    response.delete_cookie(
        key=settings.CSRF_COOKIE_NAME,
        path="/",
        httponly=False,
        secure=settings.is_cookie_secure,
        samesite=settings.COOKIE_SAMESITE,
    )


def _extract_client_ip(request: Request) -> str | None:
    forwarded_for = request.headers.get("X-Forwarded-For")
    if forwarded_for:
        return forwarded_for.split(",")[0].strip()[:45]
    if request.client:
        return request.client.host[:45]
    return None


def create_user_session(db: Session, user: User, request: Request) -> tuple[UserSession, str]:
    """Persist a new server-side session row and return it with the raw cookie token."""
    raw_session_token = generate_token()
    csrf_token = generate_token()
    expires_at = utc_now() + timedelta(days=settings.SESSION_EXPIRE_DAYS)

    session = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_session_token),
        csrf_token=csrf_token,
        user_agent=request.headers.get("User-Agent", "")[:512] or None,
        ip_address=_extract_client_ip(request),
        expires_at=expires_at,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session, raw_session_token


def register_user(
    db: Session,
    payload: RegisterRequest,
    request: Request,
) -> tuple[User, UserSession, str]:
    """Register a new user account with Argon2 password hashing and start a session."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user = User(
        full_name=payload.full_name,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        is_active=True,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    db.refresh(user)
    session, raw_session_token = create_user_session(db, user, request)
    return user, session, raw_session_token


def authenticate_user(
    db: Session,
    payload: LoginRequest,
    request: Request,
) -> tuple[User, UserSession, str]:
    """Verify credentials against Argon2 hash and create a new server-side session."""
    user = db.scalar(select(User).where(User.email == payload.email))
    stored_hash = user.hashed_password if user is not None else None

    if not verify_password(payload.password, stored_hash) or user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account has been deactivated.",
        )

    session, raw_session_token = create_user_session(db, user, request)
    return user, session, raw_session_token


def resolve_auth_context(db: Session, raw_session_token: str | None) -> AuthContext | None:
    """Validate an opaque session token against PostgreSQL and return user + session."""
    if not raw_session_token:
        return None

    token_digest = hash_token(raw_session_token)
    stmt = (
        select(UserSession)
        .options(joinedload(UserSession.user))
        .where(UserSession.token_hash == token_digest)
    )
    session = db.scalar(stmt)
    if session is None:
        return None

    if session.revoked_at is not None or ensure_utc(session.expires_at) <= utc_now():
        return None

    if session.user is None or not session.user.is_active:
        return None

    return AuthContext(user=session.user, session=session)


def revoke_session(db: Session, session: UserSession) -> None:
    """Revoke an active server-side session."""
    session.revoked_at = utc_now()
    db.add(session)
    db.commit()

