"""Authentication endpoints: CSRF initialization, registration, login, logout, and current user."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, get_current_user, get_optional_auth_context
from app.core.config import settings
from app.core.security import generate_token
from app.db.session import get_db
from app.models.session import UserSession
from app.models.user import User
from app.schemas.auth import (
    AuthSessionResponse,
    CsrfTokenResponse,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    UserResponse,
)
from app.services.auth import (
    AuthContext,
    authenticate_user,
    clear_auth_cookies,
    register_user,
    revoke_session,
    set_auth_cookies,
    set_csrf_cookie,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.get("/csrf", response_model=CsrfTokenResponse, summary="Initialize CSRF token cookie")
def get_csrf_token(
    request: Request,
    response: Response,
    auth_ctx: AuthContext | None = Depends(get_optional_auth_context),
) -> CsrfTokenResponse:
    """Return and set the CSRF token cookie for the current browser context."""
    if auth_ctx is not None:
        csrf_token = auth_ctx.session.csrf_token
    else:
        existing_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME)
        csrf_token = existing_cookie if existing_cookie else generate_token()

    set_csrf_cookie(response, csrf_token)
    return CsrfTokenResponse(csrf_token=csrf_token)


@router.post(
    "/register",
    response_model=AuthSessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Create a user account with Argon2 password hashing and start an authenticated session."""
    user, session, raw_session_token = register_user(db, payload, request)
    set_auth_cookies(response, raw_session_token, session.csrf_token)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session.csrf_token,
    )


@router.post("/login", response_model=AuthSessionResponse, summary="Authenticate with email and password")
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthSessionResponse:
    """Verify credentials and issue an HTTP-only server-side session cookie."""
    user, session, raw_session_token = authenticate_user(db, payload, request)
    set_auth_cookies(response, raw_session_token, session.csrf_token)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session.csrf_token,
    )


@router.post("/logout", response_model=MessageResponse, summary="Revoke current session and clear cookies")
def logout(
    response: Response,
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> MessageResponse:
    """Invalidate the active PostgreSQL session and clear auth cookies."""
    revoke_session(db, session)
    clear_auth_cookies(response)
    return MessageResponse(message="Logged out successfully.")


@router.get("/me", response_model=AuthSessionResponse, summary="Get current authenticated user")
def get_me(
    response: Response,
    user: User = Depends(get_current_user),
    session: UserSession = Depends(get_current_session),
) -> AuthSessionResponse:
    """Return the authenticated user resolved exclusively from the validated server-side session."""
    set_csrf_cookie(response, session.csrf_token)
    return AuthSessionResponse(
        user=UserResponse.model_validate(user),
        csrf_token=session.csrf_token,
    )

