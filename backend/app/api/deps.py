"""FastAPI dependencies for session-based authentication and CSRF verification."""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import constant_time_equals
from app.db.session import get_db
from app.models.session import UserSession
from app.models.user import User
from app.services.auth import AuthContext, resolve_auth_context

_SAFE_HTTP_METHODS = frozenset({"GET", "HEAD", "OPTIONS", "TRACE"})
_UNSET = object()


def get_optional_auth_context(
    request: Request,
    db: Session = Depends(get_db),
) -> AuthContext | None:
    """Resolve and cache the active user + session from the HTTP-only cookie."""
    cached = getattr(request.state, "_auth_context", _UNSET)
    if cached is not _UNSET:
        return cached

    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    auth_ctx = resolve_auth_context(db, raw_token)
    request.state._auth_context = auth_ctx
    return auth_ctx


def verify_csrf(
    request: Request,
    auth_ctx: AuthContext | None = Depends(get_optional_auth_context),
) -> None:
    """Enforce double-submit and session-bound CSRF protection on mutating requests."""
    if request.method.upper() in _SAFE_HTTP_METHODS:
        return

    cookie_token = request.cookies.get(settings.CSRF_COOKIE_NAME)
    header_token = request.headers.get(settings.CSRF_HEADER_NAME)

    if not cookie_token or not header_token or not constant_time_equals(cookie_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed.",
        )

    if auth_ctx is not None and not constant_time_equals(auth_ctx.session.csrf_token, header_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token does not match the active session.",
        )


def get_current_session(
    auth_ctx: AuthContext | None = Depends(get_optional_auth_context),
) -> UserSession:
    """Require a validated server-side session from the request cookie."""
    if auth_ctx is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return auth_ctx.session


def get_current_user(
    auth_ctx: AuthContext | None = Depends(get_optional_auth_context),
) -> User:
    """Identify the current user strictly from the validated server-side session."""
    if auth_ctx is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )
    return auth_ctx.user

