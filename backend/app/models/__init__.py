"""ORM models package. Import all model modules here for Alembic discovery."""

from app.db.base import Base
from app.models.application import (
    ApplicationStatus,
    ApplicationStatusHistory,
    JobApplication,
    JobType,
    WorkMode,
)
from app.models.company import Company
from app.models.gmail import GmailConnection, GmailOAuthState, GmailSyncedEmail
from app.models.reminder import ApplicationInterview, ApplicationReminder
from app.models.session import UserSession
from app.models.user import User

__all__ = [
    "ApplicationInterview",
    "ApplicationReminder",
    "ApplicationStatus",
    "ApplicationStatusHistory",
    "Base",
    "Company",
    "GmailConnection",
    "GmailOAuthState",
    "GmailSyncedEmail",
    "JobApplication",
    "JobType",
    "User",
    "UserSession",
    "WorkMode",
]
