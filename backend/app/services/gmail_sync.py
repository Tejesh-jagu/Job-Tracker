"""Gmail synchronization, suggestion review, and disconnect services."""

import base64
import html
import logging
import re
import uuid
from datetime import UTC, datetime, timedelta
from email.utils import parsedate_to_datetime

import httpx
from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.application import ApplicationStatus, ApplicationStatusHistory
from app.models.gmail import GmailConnection, GmailSyncedEmail
from app.models.user import User
from app.repositories.application import ApplicationRepository
from app.repositories.gmail import GmailRepository
from app.schemas.gmail import (
    ConfirmSuggestionRequest,
    GmailDisconnectResponse,
    GmailStatusResponse,
    GmailSuggestionItem,
    GmailSyncResponse,
    MatchedApplicationPreview,
)
from app.services.gmail_classifier import classify_email
from app.services.gmail_matcher import match_email_to_user_records
from app.services.gmail_oauth import (
    GMAIL_PROFILE_URL,
    refresh_access_token,
    revoke_refresh_token_best_effort,
)

logger = logging.getLogger(__name__)

GMAIL_MESSAGES_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages"
GMAIL_HISTORY_URL = "https://gmail.googleapis.com/gmail/v1/users/me/history"
_HTML_TAG_RE = re.compile(r"<[^>]+>")


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _decode_base64url(data: str | None) -> str:
    if not data:
        return ""
    padded = data + "=" * (-len(data) % 4)
    try:
        return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8", errors="replace")
    except Exception:
        return ""


def _extract_body_text(payload: dict | None) -> str:
    if not payload:
        return ""

    mime_type = str(payload.get("mimeType", "")).lower()
    body_data = payload.get("body", {}).get("data")

    if mime_type == "text/plain" and body_data:
        return _decode_base64url(body_data)

    parts = payload.get("parts") or []
    plain_chunks: list[str] = []
    html_chunks: list[str] = []

    for part in parts:
        part_mime = str(part.get("mimeType", "")).lower()
        if part_mime == "text/plain":
            text = _decode_base64url(part.get("body", {}).get("data"))
            if text:
                plain_chunks.append(text)
        elif part_mime == "text/html":
            raw_html = _decode_base64url(part.get("body", {}).get("data"))
            if raw_html:
                stripped = html.unescape(_HTML_TAG_RE.sub(" ", raw_html))
                html_chunks.append(" ".join(stripped.split()))
        elif part.get("parts"):
            nested = _extract_body_text(part)
            if nested:
                plain_chunks.append(nested)

    if plain_chunks:
        return "\n".join(plain_chunks)
    if html_chunks:
        return "\n".join(html_chunks)
    if body_data:
        raw = _decode_base64url(body_data)
        return " ".join(html.unescape(_HTML_TAG_RE.sub(" ", raw)).split())
    return ""


def _parse_message_date(headers_map: dict[str, str], internal_date_ms: str | None) -> datetime:
    if internal_date_ms and str(internal_date_ms).isdigit():
        return datetime.fromtimestamp(int(internal_date_ms) / 1000.0, tz=UTC)
    raw_date = headers_map.get("date")
    if raw_date:
        try:
            parsed = parsedate_to_datetime(raw_date)
            if parsed.tzinfo is None:
                return parsed.replace(tzinfo=UTC)
            return parsed.astimezone(UTC)
        except Exception:
            pass
    return _utc_now()


def _fetch_incremental_message_ids(
    client: httpx.Client,
    access_token: str,
    start_history_id: str,
) -> tuple[list[str], str | None, bool]:
    """Fetch newly added message IDs since start_history_id via Gmail History API."""
    auth_headers = {"Authorization": f"Bearer {access_token}"}
    message_ids: list[str] = []
    seen: set[str] = set()
    page_token: str | None = None
    latest_history_id: str | None = start_history_id

    for _ in range(10):
        params: dict[str, str] = {
            "startHistoryId": start_history_id,
            "historyTypes": "messageAdded",
        }
        if page_token:
            params["pageToken"] = page_token

        resp = client.get(GMAIL_HISTORY_URL, headers=auth_headers, params=params)
        if resp.status_code == 404:
            # Gmail historyId expired or invalid; caller falls back to recent list sync.
            return [], None, True
        if resp.status_code != 200:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Failed to fetch incremental Gmail history.",
            )

        payload = resp.json()
        if payload.get("historyId"):
            latest_history_id = str(payload["historyId"])

        for record in payload.get("history", []):
            for added in record.get("messagesAdded", []):
                msg_id = added.get("message", {}).get("id")
                if msg_id and msg_id not in seen:
                    seen.add(msg_id)
                    message_ids.append(msg_id)

        page_token = payload.get("nextPageToken")
        if not page_token:
            break

    return message_ids, latest_history_id, False


def _fetch_recent_message_ids(
    client: httpx.Client,
    access_token: str,
    *,
    max_results: int = 25,
) -> tuple[list[str], str | None]:
    auth_headers = {"Authorization": f"Bearer {access_token}"}
    profile_resp = client.get(GMAIL_PROFILE_URL, headers=auth_headers)
    latest_history_id: str | None = None
    if profile_resp.status_code == 200 and profile_resp.json().get("historyId"):
        latest_history_id = str(profile_resp.json()["historyId"])

    list_resp = client.get(
        GMAIL_MESSAGES_URL,
        headers=auth_headers,
        params={"q": "newer_than:30d", "maxResults": str(max_results)},
    )
    if list_resp.status_code != 200:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Failed to list recent Gmail messages.",
        )

    ids = [
        item["id"]
        for item in list_resp.json().get("messages", [])
        if item.get("id")
    ]
    return ids, latest_history_id


def get_gmail_status(db: Session, user: User) -> GmailStatusResponse:
    """Return Gmail OAuth readiness, connection status, and pending suggestion count."""
    connection = GmailRepository.get_connection_by_user(db, user.id)
    total_emails, pending_count = GmailRepository.count_synced_and_pending(db, user.id)

    if connection is None:
        return GmailStatusResponse(
            oauth_configured=settings.is_gmail_oauth_configured,
            connected=False,
            status="disconnected",
            pending_suggestions_count=0,
            total_synced_emails=0,
        )

    return GmailStatusResponse(
        oauth_configured=settings.is_gmail_oauth_configured,
        connected=connection.status == "connected",
        gmail_email=connection.gmail_email,
        scopes=connection.scopes.split(),
        status=connection.status,
        last_synced_at=connection.last_synced_at,
        next_sync_at=connection.next_sync_at,
        last_sync_error=connection.last_sync_error,
        pending_suggestions_count=pending_count,
        total_synced_emails=total_emails,
    )


def sync_user_gmail(
    db: Session,
    user: User,
    *,
    http_client: httpx.Client | None = None,
) -> GmailSyncResponse:
    """Run incremental Gmail sync, classify recruitment emails, and create review suggestions."""
    connection = GmailRepository.get_connection_by_user(db, user.id)
    if connection is None or connection.status == "disconnected":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Gmail is not connected for this account.",
        )

    owns_client = http_client is None
    client = http_client or httpx.Client(timeout=20.0)
    try:
        try:
            access_token = refresh_access_token(
                connection.encrypted_refresh_token,
                http_client=client,
            )

            latest_history_id = connection.last_history_id
            candidate_ids: list[str] = []

            if connection.last_history_id:
                candidate_ids, next_history_id, history_expired = _fetch_incremental_message_ids(
                    client,
                    access_token,
                    connection.last_history_id,
                )
                if history_expired:
                    candidate_ids, next_history_id = _fetch_recent_message_ids(client, access_token)
                if next_history_id:
                    latest_history_id = next_history_id
            else:
                candidate_ids, latest_history_id = _fetch_recent_message_ids(client, access_token)

            existing_ids = GmailRepository.get_existing_message_ids(db, user.id, candidate_ids)
            unseen_ids = [msg_id for msg_id in candidate_ids if msg_id not in existing_ids]
            skipped_duplicates = len(candidate_ids) - len(unseen_ids)

            fetched_messages = 0
            recruitment_detected = 0
            suggestions_created = 0
            auth_headers = {"Authorization": f"Bearer {access_token}"}

            for msg_id in unseen_ids:
                msg_resp = client.get(
                    f"{GMAIL_MESSAGES_URL}/{msg_id}",
                    headers=auth_headers,
                    params={"format": "full"},
                )
                if msg_resp.status_code != 200:
                    continue

                fetched_messages += 1
                msg_data = msg_resp.json()
                if msg_data.get("historyId"):
                    latest_history_id = str(msg_data["historyId"])

                payload = msg_data.get("payload", {})
                headers_map = {
                    str(h.get("name", "")).lower(): str(h.get("value", ""))
                    for h in payload.get("headers", [])
                }
                sender = headers_map.get("from", "Unknown sender")[:320]
                subject = (headers_map.get("subject") or "(No subject)")[:500]
                snippet = str(msg_data.get("snippet", ""))[:1000] or None
                body_text = _extract_body_text(payload) or (snippet or "")
                body_preview = body_text[:4000] if body_text else snippet
                received_at = _parse_message_date(headers_map, msg_data.get("internalDate"))

                classification = classify_email(sender, subject, body_text)

                matched_company_id = None
                matched_company_name = None
                matched_application_id = None
                match_confidence = None
                match_reason = None
                review_status = "ignored"

                if classification.is_recruitment_email:
                    recruitment_detected += 1
                    review_status = "pending"
                    match = match_email_to_user_records(
                        db,
                        user.id,
                        sender=sender,
                        subject=subject,
                        body_text=body_text,
                    )
                    matched_company_id = match.company_id
                    matched_company_name = match.company_name
                    matched_application_id = match.application_id
                    match_confidence = match.confidence
                    match_reason = match.reason

                synced_row = GmailSyncedEmail(
                    user_id=user.id,
                    connection_id=connection.id,
                    gmail_message_id=msg_id,
                    gmail_thread_id=msg_data.get("threadId"),
                    sender=sender,
                    subject=subject,
                    snippet=snippet,
                    body_preview=body_preview if classification.is_recruitment_email else None,
                    received_at=received_at,
                    is_recruitment_email=classification.is_recruitment_email,
                    classification=classification.classification,
                    suggested_status=classification.suggested_status,
                    matched_company_id=matched_company_id,
                    matched_company_name=matched_company_name,
                    matched_application_id=matched_application_id,
                    match_confidence=match_confidence,
                    match_reason=match_reason,
                    review_status=review_status,
                )
                try:
                    GmailRepository.save_synced_email(db, synced_row)
                    if classification.is_recruitment_email:
                        suggestions_created += 1
                except IntegrityError:
                    db.rollback()
                    skipped_duplicates += 1

            now = _utc_now()
            connection.last_synced_at = now
            connection.next_sync_at = now + timedelta(seconds=settings.GMAIL_SYNC_INTERVAL_SECONDS)
            connection.last_history_id = latest_history_id
            connection.last_sync_error = None
            connection.status = "connected"
            GmailRepository.save_connection(db, connection)

            return GmailSyncResponse(
                fetched_messages=fetched_messages,
                skipped_duplicates=skipped_duplicates,
                recruitment_detected=recruitment_detected,
                suggestions_created=suggestions_created,
                last_synced_at=now,
            )
        except HTTPException as exc:
            connection.last_sync_error = str(exc.detail)[:500]
            connection.next_sync_at = _utc_now() + timedelta(
                seconds=settings.GMAIL_SYNC_INTERVAL_SECONDS
            )
            GmailRepository.save_connection(db, connection)
            raise
        except httpx.HTTPError as exc:
            connection.last_sync_error = "Network error communicating with Gmail API."
            connection.next_sync_at = _utc_now() + timedelta(
                seconds=settings.GMAIL_SYNC_INTERVAL_SECONDS
            )
            GmailRepository.save_connection(db, connection)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Network error communicating with Gmail API.",
            ) from exc
        except (RuntimeError, ValueError) as exc:
            connection.last_sync_error = "Unable to decrypt stored Gmail credentials."
            connection.next_sync_at = _utc_now() + timedelta(
                seconds=settings.GMAIL_SYNC_INTERVAL_SECONDS
            )
            GmailRepository.save_connection(db, connection)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Unable to decrypt stored Gmail credentials.",
            ) from exc
    finally:
        if owns_client:
            client.close()


def _serialize_suggestion(row: GmailSyncedEmail) -> GmailSuggestionItem:
    preview: MatchedApplicationPreview | None = None
    if row.matched_application is not None:
        company_name = row.matched_company_name or (
            row.matched_application.company.name if row.matched_application.company else ""
        )
        preview = MatchedApplicationPreview(
            id=row.matched_application.id,
            job_title=row.matched_application.job_title,
            status=row.matched_application.status,
            company_name=company_name,
        )

    return GmailSuggestionItem(
        id=row.id,
        gmail_message_id=row.gmail_message_id,
        sender=row.sender,
        subject=row.subject,
        snippet=row.snippet,
        body_preview=row.body_preview,
        received_at=row.received_at,
        classification=row.classification,
        suggested_status=row.suggested_status,
        matched_company_id=row.matched_company_id,
        matched_company_name=row.matched_company_name,
        matched_application_id=row.matched_application_id,
        matched_application=preview,
        match_confidence=row.match_confidence,
        match_reason=row.match_reason,
        review_status=row.review_status,  # type: ignore[arg-type]
        reviewed_at=row.reviewed_at,
    )


def list_suggestions(
    db: Session,
    user: User,
    *,
    review_status: str | None = "pending",
) -> list[GmailSuggestionItem]:
    """List detected recruitment emails scoped strictly to user."""
    rows = GmailRepository.list_recruitment_suggestions(
        db,
        user.id,
        review_status=review_status,
    )
    return [_serialize_suggestion(row) for row in rows]


def confirm_suggestion(
    db: Session,
    user: User,
    email_id: uuid.UUID,
    payload: ConfirmSuggestionRequest,
) -> GmailSuggestionItem:
    """Confirm a Gmail suggestion and apply the status update to the user's application."""
    synced = GmailRepository.get_synced_email_by_id(db, user.id, email_id)
    if synced is None or not synced.is_recruitment_email:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email suggestion not found.",
        )

    target_app_id = payload.application_id or synced.matched_application_id
    if target_app_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Please select an application to update.",
        )

    application = ApplicationRepository.get_by_id(db, user.id, target_app_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected job application not found.",
        )

    target_status: ApplicationStatus | None = payload.status or synced.suggested_status
    if target_status is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="A target status is required to confirm this suggestion.",
        )

    now = _utc_now()
    if application.status != target_status:
        history_entry = ApplicationStatusHistory(
            application_id=application.id,
            user_id=user.id,
            from_status=application.status,
            to_status=target_status,
            note=payload.note or f"Confirmed from Gmail email: {synced.subject[:200]}",
            changed_at=now,
        )
        application.status = target_status
        ApplicationRepository.update_with_optional_history(
            db,
            application,
            history_entry=history_entry,
        )

    synced.matched_application_id = application.id
    synced.matched_company_id = application.company_id
    synced.matched_company_name = application.company.name
    synced.review_status = "confirmed"
    synced.reviewed_at = now
    saved = GmailRepository.save_synced_email(db, synced)
    reloaded = GmailRepository.get_synced_email_by_id(db, user.id, saved.id)
    assert reloaded is not None
    return _serialize_suggestion(reloaded)


def dismiss_suggestion(
    db: Session,
    user: User,
    email_id: uuid.UUID,
) -> GmailSuggestionItem:
    """Dismiss a Gmail status suggestion without changing any application status."""
    synced = GmailRepository.get_synced_email_by_id(db, user.id, email_id)
    if synced is None or not synced.is_recruitment_email:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Email suggestion not found.",
        )

    synced.review_status = "dismissed"
    synced.reviewed_at = _utc_now()
    saved = GmailRepository.save_synced_email(db, synced)
    reloaded = GmailRepository.get_synced_email_by_id(db, user.id, saved.id)
    assert reloaded is not None
    return _serialize_suggestion(reloaded)


def disconnect_gmail(
    db: Session,
    user: User,
    *,
    http_client: httpx.Client | None = None,
) -> GmailDisconnectResponse:
    """Revoke OAuth token and delete the user's Gmail connection and all synced email data."""
    connection = GmailRepository.get_connection_by_user(db, user.id)
    if connection is not None:
        revoke_refresh_token_best_effort(
            connection.encrypted_refresh_token,
            http_client=http_client,
        )

    deleted_emails = GmailRepository.delete_user_gmail_data(db, user.id)
    return GmailDisconnectResponse(
        message="Gmail disconnected and synced email data deleted.",
        deleted_emails_count=deleted_emails,
    )

