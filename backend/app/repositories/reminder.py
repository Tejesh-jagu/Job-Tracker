"""Repository for user-scoped reminders, interviews, and recommendation engine queries."""

import uuid
from datetime import datetime

from sqlalchemy import case, exists, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.application import (
    ApplicationStatus,
    ApplicationStatusHistory,
    JobApplication,
)
from app.models.company import Company
from app.models.reminder import ApplicationInterview, ApplicationReminder

ACTIVE_APPLICATION_STATUSES = (
    ApplicationStatus.APPLIED,
    ApplicationStatus.RECEIVED,
    ApplicationStatus.UNDER_REVIEW,
    ApplicationStatus.SHORTLISTED,
    ApplicationStatus.INTERVIEW,
)

INTERVIEW_CONVERTED_STATUSES = (
    ApplicationStatus.INTERVIEW,
    ApplicationStatus.SELECTED,
)


class ReminderRepository:
    """Encapsulates all reminder, interview, and insights queries scoped by user_id."""

    @staticmethod
    def list_reminders(
        db: Session,
        user_id: uuid.UUID,
        *,
        status_filter: str | None = None,
    ) -> list[ApplicationReminder]:
        stmt = (
            select(ApplicationReminder)
            .options(
                joinedload(ApplicationReminder.application).joinedload(JobApplication.company)
            )
            .where(ApplicationReminder.user_id == user_id)
        )
        if status_filter == "completed":
            stmt = stmt.where(ApplicationReminder.status == "completed")
        elif status_filter == "open":
            stmt = stmt.where(ApplicationReminder.status.in_(("pending", "overdue")))

        stmt = stmt.order_by(ApplicationReminder.due_at.asc(), ApplicationReminder.created_at.desc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_reminder_by_id(
        db: Session,
        user_id: uuid.UUID,
        reminder_id: uuid.UUID,
    ) -> ApplicationReminder | None:
        stmt = (
            select(ApplicationReminder)
            .options(
                joinedload(ApplicationReminder.application).joinedload(JobApplication.company)
            )
            .where(
                ApplicationReminder.id == reminder_id,
                ApplicationReminder.user_id == user_id,
            )
        )
        return db.scalar(stmt)

    @staticmethod
    def save_reminder(db: Session, reminder: ApplicationReminder) -> ApplicationReminder:
        db.add(reminder)
        db.commit()
        db.refresh(reminder)
        return reminder

    @staticmethod
    def delete_reminder(db: Session, reminder: ApplicationReminder) -> None:
        db.delete(reminder)
        db.commit()

    @staticmethod
    def mark_overdue_pending_reminders(db: Session, now: datetime) -> int:
        """Mark all pending reminders past due_at as overdue across users."""
        stmt = select(ApplicationReminder).where(
            ApplicationReminder.status == "pending",
            ApplicationReminder.due_at <= now,
        )
        due_rows = list(db.scalars(stmt).all())
        for row in due_rows:
            row.status = "overdue"
            row.last_checked_at = now
            db.add(row)
        if due_rows:
            db.commit()
        return len(due_rows)

    @staticmethod
    def list_interviews(
        db: Session,
        user_id: uuid.UUID,
        *,
        upcoming_only: bool = False,
        now: datetime | None = None,
    ) -> list[ApplicationInterview]:
        stmt = (
            select(ApplicationInterview)
            .options(
                joinedload(ApplicationInterview.application).joinedload(JobApplication.company)
            )
            .where(ApplicationInterview.user_id == user_id)
        )
        if upcoming_only and now is not None:
            stmt = stmt.where(
                ApplicationInterview.status == "scheduled",
                ApplicationInterview.scheduled_at >= now,
            )
        stmt = stmt.order_by(ApplicationInterview.scheduled_at.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_interview_by_id(
        db: Session,
        user_id: uuid.UUID,
        interview_id: uuid.UUID,
    ) -> ApplicationInterview | None:
        stmt = (
            select(ApplicationInterview)
            .options(
                joinedload(ApplicationInterview.application).joinedload(JobApplication.company)
            )
            .where(
                ApplicationInterview.id == interview_id,
                ApplicationInterview.user_id == user_id,
            )
        )
        return db.scalar(stmt)

    @staticmethod
    def save_interview(db: Session, interview: ApplicationInterview) -> ApplicationInterview:
        db.add(interview)
        db.commit()
        db.refresh(interview)
        return interview

    @staticmethod
    def delete_interview(db: Session, interview: ApplicationInterview) -> None:
        db.delete(interview)
        db.commit()

    @staticmethod
    def list_active_applications_with_history(
        db: Session,
        user_id: uuid.UUID,
    ) -> list[JobApplication]:
        """Fetch active applications with company and status history for staleness checks."""
        stmt = (
            select(JobApplication)
            .options(
                joinedload(JobApplication.company),
                selectinload(JobApplication.status_history),
                selectinload(JobApplication.reminders),
            )
            .where(
                JobApplication.user_id == user_id,
                JobApplication.status.in_(ACTIVE_APPLICATION_STATUSES),
            )
            .order_by(JobApplication.applied_at.asc())
        )
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_outcome_rates(db: Session, user_id: uuid.UUID) -> dict[str, int]:
        """Compute total, interview-converted, and selected counts for user_id."""
        history_exists = exists(
            select(ApplicationStatusHistory.id).where(
                ApplicationStatusHistory.application_id == JobApplication.id,
                ApplicationStatusHistory.user_id == JobApplication.user_id,
                ApplicationStatusHistory.to_status.in_(INTERVIEW_CONVERTED_STATUSES),
            )
        )
        converted_expr = or_(
            JobApplication.status.in_(INTERVIEW_CONVERTED_STATUSES),
            history_exists,
        )

        stmt = select(
            func.count(JobApplication.id).label("total_applications"),
            func.coalesce(func.sum(case((converted_expr, 1), else_=0)), 0).label("interview_count"),
            func.coalesce(
                func.sum(case((JobApplication.status == ApplicationStatus.SELECTED, 1), else_=0)),
                0,
            ).label("selection_count"),
        ).where(JobApplication.user_id == user_id)

        row = db.execute(stmt).mappings().one()
        return {key: int(row[key] or 0) for key in row.keys()}

    @staticmethod
    def get_job_title_comparison(db: Session, user_id: uuid.UUID) -> list[dict[str, object]]:
        """Compare application outcomes grouped by normalized job title."""
        history_exists = exists(
            select(ApplicationStatusHistory.id).where(
                ApplicationStatusHistory.application_id == JobApplication.id,
                ApplicationStatusHistory.user_id == JobApplication.user_id,
                ApplicationStatusHistory.to_status.in_(INTERVIEW_CONVERTED_STATUSES),
            )
        )
        converted_expr = or_(
            JobApplication.status.in_(INTERVIEW_CONVERTED_STATUSES),
            history_exists,
        )

        stmt = (
            select(
                func.min(JobApplication.job_title).label("role_title"),
                func.count(JobApplication.id).label("total_applications"),
                func.coalesce(func.sum(case((converted_expr, 1), else_=0)), 0).label(
                    "interviews_reached"
                ),
                func.coalesce(
                    func.sum(
                        case((JobApplication.status == ApplicationStatus.SELECTED, 1), else_=0)
                    ),
                    0,
                ).label("selected_count"),
                func.coalesce(
                    func.sum(
                        case((JobApplication.status == ApplicationStatus.REJECTED, 1), else_=0)
                    ),
                    0,
                ).label("rejected_count"),
            )
            .join(Company, JobApplication.company_id == Company.id)
            .where(
                JobApplication.user_id == user_id,
                Company.user_id == user_id,
            )
            .group_by(JobApplication.normalized_job_title)
            .order_by(func.count(JobApplication.id).desc(), func.min(JobApplication.job_title).asc())
        )
        return [dict(row) for row in db.execute(stmt).mappings().all()]

