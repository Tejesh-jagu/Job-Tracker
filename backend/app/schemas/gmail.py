"""Pydantic schemas for Gmail OAuth connection, sync results, and review suggestions."""

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.models.application import ApplicationStatus


class GmailConnectResponse(BaseModel):
    """Google OAuth 2.0 authorization URL response."""

    authorization_url: str


class GmailStatusResponse(BaseModel):
    """Current Gmail integration connection status for the authenticated user."""

    oauth_configured: bool
    connected: bool
    gmail_email: str | None = None
    scopes: list[str] = []
    status: str = "disconnected"
    last_synced_at: datetime | None = None
    next_sync_at: datetime | None = None
    last_sync_error: str | None = None
    pending_suggestions_count: int = 0
    total_synced_emails: int = 0


class GmailSyncResponse(BaseModel):
    """Summary returned after a manual Gmail synchronization run."""

    fetched_messages: int
    skipped_duplicates: int
    recruitment_detected: int
    suggestions_created: int
    last_synced_at: datetime


class MatchedApplicationPreview(BaseModel):
    """Compact summary of a matched job application."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    job_title: str
    status: ApplicationStatus
    company_name: str


class GmailSuggestionItem(BaseModel):
    """Detected recruitment email awaiting or completed user review."""

    id: uuid.UUID
    gmail_message_id: str
    sender: str
    subject: str
    snippet: str | None
    body_preview: str | None
    received_at: datetime
    classification: str | None
    suggested_status: ApplicationStatus | None
    matched_company_id: uuid.UUID | None
    matched_company_name: str | None
    matched_application_id: uuid.UUID | None
    matched_application: MatchedApplicationPreview | None = None
    match_confidence: str | None
    match_reason: str | None
    review_status: Literal["pending", "confirmed", "dismissed", "ignored"]
    reviewed_at: datetime | None


class ConfirmSuggestionRequest(BaseModel):
    """User confirmation payload to apply a suggested status to an application."""

    model_config = ConfigDict(extra="forbid")

    application_id: uuid.UUID | None = None
    status: ApplicationStatus | None = None
    note: str | None = Field(default=None, max_length=500)


class GmailDisconnectResponse(BaseModel):
    """Confirmation payload after disconnecting Gmail and wiping synced email data."""

    message: str
    deleted_emails_count: int

