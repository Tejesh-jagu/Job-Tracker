"""Background asyncio scheduler for incremental Gmail synchronization."""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.user import User
from app.repositories.gmail import GmailRepository
from app.services.gmail_sync import sync_user_gmail

logger = logging.getLogger(__name__)


def run_due_gmail_syncs() -> int:
    """Synchronize all active Gmail connections whose next_sync_at is due."""
    if not settings.is_gmail_oauth_configured:
        return 0

    synced_count = 0
    with SessionLocal() as db:
        now = datetime.now(UTC)
        due_connections = GmailRepository.list_due_connections(db, now)
        for conn in due_connections:
            user = db.scalar(select(User).where(User.id == conn.user_id, User.is_active.is_(True)))
            if user is None:
                continue
            try:
                sync_user_gmail(db, user)
                synced_count += 1
            except Exception as exc:
                logger.warning("Scheduled Gmail sync failed for user %s: %s", user.id, exc)
    return synced_count


async def gmail_sync_loop(stop_event: asyncio.Event) -> None:
    """Periodically trigger incremental Gmail sync until application shutdown."""
    poll_interval = max(60, min(settings.GMAIL_SYNC_INTERVAL_SECONDS, 300))
    while not stop_event.is_set():
        try:
            await asyncio.to_thread(run_due_gmail_syncs)
        except Exception as exc:
            logger.warning("Gmail scheduler loop error: %s", exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=poll_interval)
        except TimeoutError:
            continue

