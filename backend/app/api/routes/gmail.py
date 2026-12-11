"""Gmail OAuth 2.0, synchronization, and email suggestion review endpoints."""

import uuid
from typing import Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_session, get_current_user
from app.core.config import settings
from app.db.session import get_db
from app.models.session import UserSession
from app.models.user import User
from app.schemas.gmail import (
    ConfirmSuggestionRequest,
    GmailConnectResponse,
    GmailDisconnectResponse,
    GmailStatusResponse,
    GmailSuggestionItem,
    GmailSyncResponse,
)
from app.services import gmail_oauth, gmail_sync

router = APIRouter(prefix="/gmail", tags=["Gmail"])


@router.get("/status", response_model=GmailStatusResponse, summary="Get Gmail connection status")
def get_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailStatusResponse:
    """Return Gmail OAuth configuration status, connection metadata, and pending suggestions count."""
    return gmail_sync.get_gmail_status(db, current_user)


@router.post("/connect", response_model=GmailConnectResponse, summary="Start Gmail OAuth 2.0 flow")
def connect_gmail(
    response: Response,
    current_user: User = Depends(get_current_user),
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> GmailConnectResponse:
    """Create a PKCE + state-protected Google OAuth authorization URL."""
    auth_url, raw_state = gmail_oauth.create_oauth_authorization(
        db,
        current_user,
        current_session,
    )
    gmail_oauth.set_oauth_state_cookie(response, raw_state)
    return GmailConnectResponse(authorization_url=auth_url)


@router.get("/callback", summary="Handle Google OAuth 2.0 callback")
def gmail_callback(
    request: Request,
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    current_session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> RedirectResponse:
    """Validate OAuth state, exchange code for encrypted refresh token, and redirect to UI."""
    base_redirect = f"{settings.FRONTEND_APP_URL.rstrip('/')}/gmail"

    if error:
        redirect = RedirectResponse(
            url=f"{base_redirect}?oauth_error={quote(error)}",
            status_code=302,
        )
        gmail_oauth.clear_oauth_state_cookie(redirect)
        return redirect

    cookie_state = request.cookies.get(settings.GMAIL_OAUTH_STATE_COOKIE_NAME)
    gmail_oauth.exchange_code_and_connect(
        db,
        current_user,
        current_session,
        state_param=state,
        code=code,
        cookie_state=cookie_state,
    )

    redirect = RedirectResponse(url=f"{base_redirect}?connected=true", status_code=302)
    gmail_oauth.clear_oauth_state_cookie(redirect)
    return redirect


@router.post("/sync", response_model=GmailSyncResponse, summary="Trigger manual Gmail sync")
def sync_gmail(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailSyncResponse:
    """Perform incremental Gmail synchronization and detect recruitment emails."""
    return gmail_sync.sync_user_gmail(db, current_user)


@router.get(
    "/suggestions",
    response_model=list[GmailSuggestionItem],
    summary="List detected recruitment emails and status suggestions",
)
def list_suggestions(
    review_status: Literal["pending", "confirmed", "dismissed", "all"] = Query(default="pending"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[GmailSuggestionItem]:
    """List detected recruitment emails and status update suggestions for review."""
    return gmail_sync.list_suggestions(db, current_user, review_status=review_status)


@router.post(
    "/suggestions/{email_id}/confirm",
    response_model=GmailSuggestionItem,
    summary="Confirm an email suggestion and update application status",
)
def confirm_suggestion(
    email_id: uuid.UUID,
    payload: ConfirmSuggestionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailSuggestionItem:
    """Apply the confirmed status update to the selected job application."""
    return gmail_sync.confirm_suggestion(db, current_user, email_id, payload)


@router.post(
    "/suggestions/{email_id}/dismiss",
    response_model=GmailSuggestionItem,
    summary="Dismiss an email suggestion without updating application status",
)
def dismiss_suggestion(
    email_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailSuggestionItem:
    """Dismiss a detected recruitment email suggestion."""
    return gmail_sync.dismiss_suggestion(db, current_user, email_id)


@router.post(
    "/disconnect",
    response_model=GmailDisconnectResponse,
    summary="Disconnect Gmail and delete all synced email data",
)
def disconnect_gmail(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> GmailDisconnectResponse:
    """Revoke Gmail OAuth token and delete connection and synced emails for current user."""
    return gmail_sync.disconnect_gmail(db, current_user)

