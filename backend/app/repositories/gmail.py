"""Repository for user-scoped Gmail OAuth state, connection, and synced email queries."""

import uuid
from datetime import datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session, joinedload

from app.models.gmail import GmailConnection, GmailOAuthState, GmailSyncedEmail


class GmailRepository:
    """Encapsulates all Gmail integration database queries scoped by user_id."""

    @staticmethod
    def create_oauth_state(db: Session, state_row: GmailOAuthState) -> GmailOAuthState:
        db.add(state_row)
        db.commit()
        db.refresh(state_row)
        return state_row

    @staticmethod
    def get_oauth_state_by_hash(
        db: Session,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        state_hash: str,
    ) -> GmailOAuthState | None:
        stmt = select(GmailOAuthState).where(
            GmailOAuthState.state_hash == state_hash,
            GmailOAuthState.user_id == user_id,
            GmailOAuthState.session_id == session_id,
        )
        return db.scalar(stmt)

    @staticmethod
    def save_oauth_state(db: Session, state_row: GmailOAuthState) -> GmailOAuthState:
        db.add(state_row)
        db.commit()
        db.refresh(state_row)
        return state_row

    @staticmethod
    def get_connection_by_user(db: Session, user_id: uuid.UUID) -> GmailConnection | None:
        stmt = select(GmailConnection).where(GmailConnection.user_id == user_id)
        return db.scalar(stmt)

    @staticmethod
    def list_due_connections(db: Session, now: datetime) -> list[GmailConnection]:
        """Return active connections whose scheduled next_sync_at is due."""
        stmt = select(GmailConnection).where(
            GmailConnection.status == "connected",
            (GmailConnection.next_sync_at.is_(None)) | (GmailConnection.next_sync_at <= now),
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def save_connection(db: Session, connection: GmailConnection) -> GmailConnection:
        db.add(connection)
        db.commit()
        db.refresh(connection)
        return connection

    @staticmethod
    def get_existing_message_ids(
        db: Session,
        user_id: uuid.UUID,
        message_ids: list[str],
    ) -> set[str]:
        """Return the subset of message_ids already processed for this user."""
        if not message_ids:
            return set()
        stmt = select(GmailSyncedEmail.gmail_message_id).where(
            GmailSyncedEmail.user_id == user_id,
            GmailSyncedEmail.gmail_message_id.in_(message_ids),
        )
        return set(db.scalars(stmt).all())

    @staticmethod
    def save_synced_email(db: Session, email_row: GmailSyncedEmail) -> GmailSyncedEmail:
        db.add(email_row)
        db.commit()
        db.refresh(email_row)
        return email_row

    @staticmethod
    def list_recruitment_suggestions(
        db: Session,
        user_id: uuid.UUID,
        *,
        review_status: str | None = None,
    ) -> list[GmailSyncedEmail]:
        """Return detected recruitment emails scoped strictly to user_id."""
        stmt = (
            select(GmailSyncedEmail)
            .options(joinedload(GmailSyncedEmail.matched_application))
            .where(
                GmailSyncedEmail.user_id == user_id,
                GmailSyncedEmail.is_recruitment_email.is_(True),
            )
            .order_by(GmailSyncedEmail.received_at.desc(), GmailSyncedEmail.created_at.desc())
        )
        if review_status and review_status != "all":
            stmt = stmt.where(GmailSyncedEmail.review_status == review_status)
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_synced_email_by_id(
        db: Session,
        user_id: uuid.UUID,
        email_id: uuid.UUID,
    ) -> GmailSyncedEmail | None:
        stmt = (
            select(GmailSyncedEmail)
            .options(joinedload(GmailSyncedEmail.matched_application))
            .where(
                GmailSyncedEmail.id == email_id,
                GmailSyncedEmail.user_id == user_id,
            )
        )
        return db.scalar(stmt)

    @staticmethod
    def count_synced_and_pending(
        db: Session,
        user_id: uuid.UUID,
    ) -> tuple[int, int]:
        total = (
            db.scalar(
                select(func.count(GmailSyncedEmail.id)).where(
                    GmailSyncedEmail.user_id == user_id,
                )
            )
            or 0
        )
        pending = (
            db.scalar(
                select(func.count(GmailSyncedEmail.id)).where(
                    GmailSyncedEmail.user_id == user_id,
                    GmailSyncedEmail.is_recruitment_email.is_(True),
                    GmailSyncedEmail.review_status == "pending",
                )
            )
            or 0
        )
        return int(total), int(pending)

    @staticmethod
    def delete_user_gmail_data(db: Session, user_id: uuid.UUID) -> int:
        """Delete all synced emails, OAuth states, and connection rows for user_id."""
        deleted_emails = db.execute(
            delete(GmailSyncedEmail).where(GmailSyncedEmail.user_id == user_id)
        ).rowcount or 0
        db.execute(delete(GmailOAuthState).where(GmailOAuthState.user_id == user_id))
        db.execute(delete(GmailConnection).where(GmailConnection.user_id == user_id))
        db.commit()
        return int(deleted_emails)

