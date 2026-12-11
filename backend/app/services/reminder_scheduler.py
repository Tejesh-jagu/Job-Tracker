"""Background asyncio job for scheduled reminder overdue checks."""

import asyncio
import logging
from datetime import UTC, datetime

from app.core.config import settings
from app.db.session import SessionLocal
from app.repositories.reminder import ReminderRepository

logger = logging.getLogger(__name__)


def run_due_reminder_checks(now: datetime | None = None) -> int:
    """Check pending reminders and mark any past-due reminders as overdue."""
    ref_now = now or datetime.now(UTC)
    with SessionLocal() as db:
        return ReminderRepository.mark_overdue_pending_reminders(db, ref_now)


async def reminder_check_loop(stop_event: asyncio.Event) -> None:
    """Periodically check for overdue reminders until application shutdown."""
    interval = max(30, settings.REMINDER_CHECK_INTERVAL_SECONDS)
    while not stop_event.is_set():
        try:
            updated = await asyncio.to_thread(run_due_reminder_checks)
            if updated > 0:
                logger.info("Marked %d reminder(s) as overdue.", updated)
        except Exception as exc:
            logger.warning("Scheduled reminder check failed: %s", exc)

        try:
            await asyncio.wait_for(stop_event.wait(), timeout=interval)
        except TimeoutError:
            continue

