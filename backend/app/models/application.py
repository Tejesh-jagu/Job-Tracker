"""Job application and status history ORM models."""

from __future__ import annotations

import enum
import uuid
from datetime import date, datetime
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.company import Company
    from app.models.reminder import ApplicationInterview, ApplicationReminder
    from app.models.user import User


class ApplicationStatus(str, enum.Enum):
    """Supported lifecycle statuses for a tracked job application."""

    APPLIED = "Applied"
    RECEIVED = "Received"
    UNDER_REVIEW = "Under Review"
    SHORTLISTED = "Shortlisted"
    INTERVIEW = "Interview"
    SELECTED = "Selected"
    REJECTED = "Rejected"
    WITHDRAWN = "Withdrawn"
    NO_RESPONSE = "No Response"


class JobType(str, enum.Enum):
    """Employment types for a job posting."""

    FULL_TIME = "Full-time"
    PART_TIME = "Part-time"
    CONTRACT = "Contract"
    INTERNSHIP = "Internship"
    FREELANCE = "Freelance"


class WorkMode(str, enum.Enum):
    """Work arrangement options for a role."""

    REMOTE = "Remote"
    HYBRID = "Hybrid"
    ONSITE = "Onsite"


class JobApplication(TimestampMixin, Base):
    """Job application owned by a single authenticated user."""

    __tablename__ = "job_applications"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    company_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    job_title: Mapped[str] = mapped_column(String(160), nullable=False)
    normalized_job_title: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    status: Mapped[ApplicationStatus] = mapped_column(
        Enum(
            ApplicationStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=ApplicationStatus.APPLIED,
        nullable=False,
        index=True,
    )
    job_type: Mapped[JobType] = mapped_column(
        Enum(
            JobType,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=JobType.FULL_TIME,
        nullable=False,
        index=True,
    )
    work_mode: Mapped[WorkMode] = mapped_column(
        Enum(
            WorkMode,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=24,
        ),
        default=WorkMode.REMOTE,
        nullable=False,
    )
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    salary_min: Mapped[int | None] = mapped_column(Integer, nullable=True)
    salary_max: Mapped[int | None] = mapped_column(Integer, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    career_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    job_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    resume_version: Mapped[str | None] = mapped_column(String(120), nullable=True)
    applied_at: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    follow_up_at: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    user: Mapped[User] = relationship(back_populates="applications")
    company: Mapped[Company] = relationship(back_populates="applications")
    status_history: Mapped[list[ApplicationStatusHistory]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="desc(ApplicationStatusHistory.changed_at)",
    )
    reminders: Mapped[list[ApplicationReminder]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )
    interviews: Mapped[list[ApplicationInterview]] = relationship(
        back_populates="application",
        cascade="all, delete-orphan",
    )


class ApplicationStatusHistory(TimestampMixin, Base):
    """Immutable audit trail of status transitions for a job application."""

    __tablename__ = "application_status_history"

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    application_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("job_applications.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    from_status: Mapped[ApplicationStatus | None] = mapped_column(
        Enum(
            ApplicationStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=True,
    )
    to_status: Mapped[ApplicationStatus] = mapped_column(
        Enum(
            ApplicationStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=False,
    )
    note: Mapped[str | None] = mapped_column(String(500), nullable=True)
    changed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    application: Mapped[JobApplication] = relationship(back_populates="status_history")
