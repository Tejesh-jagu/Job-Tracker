"""SQL aggregation repository for user-scoped dashboard analytics."""

import uuid
from datetime import date

from sqlalchemy import ColumnElement, and_, case, exists, func, or_, select
from sqlalchemy.orm import Session

from app.models.application import (
    ApplicationStatus,
    ApplicationStatusHistory,
    JobApplication,
)
from app.models.company import Company

TERMINAL_STATUSES = (
    ApplicationStatus.SELECTED,
    ApplicationStatus.REJECTED,
    ApplicationStatus.WITHDRAWN,
)

INTERVIEW_CONVERTED_STATUSES = (
    ApplicationStatus.INTERVIEW,
    ApplicationStatus.SELECTED,
)


def _base_conditions(
    user_id: uuid.UUID,
    start_date: date | None,
    end_date: date | None,
) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [JobApplication.user_id == user_id]
    if start_date is not None:
        conditions.append(JobApplication.applied_at >= start_date)
    if end_date is not None:
        conditions.append(JobApplication.applied_at <= end_date)
    return conditions


def _interview_converted_predicate() -> ColumnElement[bool]:
    """True when an application reached Interview or Selected currently or in status history."""
    history_exists = exists(
        select(ApplicationStatusHistory.id).where(
            ApplicationStatusHistory.application_id == JobApplication.id,
            ApplicationStatusHistory.user_id == JobApplication.user_id,
            ApplicationStatusHistory.to_status.in_(INTERVIEW_CONVERTED_STATUSES),
        )
    )
    return or_(
        JobApplication.status.in_(INTERVIEW_CONVERTED_STATUSES),
        history_exists,
    )


class AnalyticsRepository:
    """Executes efficient SQL aggregation queries strictly scoped by user_id."""

    @staticmethod
    def get_summary_counts(
        db: Session,
        user_id: uuid.UUID,
        *,
        today: date,
        month_start: date,
        month_end: date,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, int]:
        """Compute all KPI summary counters in a single SQL aggregation query."""
        conditions = _base_conditions(user_id, start_date, end_date)
        converted_expr = _interview_converted_predicate()

        stmt = select(
            func.count(JobApplication.id).label("total_applications"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                JobApplication.applied_at >= month_start,
                                JobApplication.applied_at <= month_end,
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("applications_this_month"),
            func.coalesce(
                func.sum(
                    case((JobApplication.status == ApplicationStatus.UNDER_REVIEW, 1), else_=0)
                ),
                0,
            ).label("under_review"),
            func.coalesce(
                func.sum(
                    case((JobApplication.status == ApplicationStatus.INTERVIEW, 1), else_=0)
                ),
                0,
            ).label("interviews"),
            func.coalesce(
                func.sum(
                    case((JobApplication.status == ApplicationStatus.SELECTED, 1), else_=0)
                ),
                0,
            ).label("selected"),
            func.coalesce(
                func.sum(
                    case((JobApplication.status == ApplicationStatus.REJECTED, 1), else_=0)
                ),
                0,
            ).label("rejected"),
            func.coalesce(
                func.sum(
                    case(
                        (
                            and_(
                                JobApplication.follow_up_at.is_not(None),
                                JobApplication.follow_up_at <= today,
                                JobApplication.status.notin_(TERMINAL_STATUSES),
                            ),
                            1,
                        ),
                        else_=0,
                    )
                ),
                0,
            ).label("follow_ups_due"),
            func.coalesce(
                func.sum(case((converted_expr, 1), else_=0)),
                0,
            ).label("interviews_converted"),
        ).where(*conditions)

        row = db.execute(stmt).mappings().one()
        return {key: int(row[key] or 0) for key in row.keys()}

    @staticmethod
    def get_daily_activity_and_conversions(
        db: Session,
        user_id: uuid.UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> list[tuple[date, int, int]]:
        """Return (applied_at, total_count, converted_count) grouped by applied_at."""
        conditions = _base_conditions(user_id, start_date, end_date)
        converted_expr = _interview_converted_predicate()

        stmt = (
            select(
                JobApplication.applied_at,
                func.count(JobApplication.id).label("total_count"),
                func.coalesce(
                    func.sum(case((converted_expr, 1), else_=0)),
                    0,
                ).label("converted_count"),
            )
            .where(*conditions)
            .group_by(JobApplication.applied_at)
            .order_by(JobApplication.applied_at.asc())
        )
        rows = db.execute(stmt).all()
        return [(row[0], int(row[1]), int(row[2])) for row in rows]

    @staticmethod
    def get_status_counts(
        db: Session,
        user_id: uuid.UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[ApplicationStatus, int]:
        """Return application counts grouped by status."""
        conditions = _base_conditions(user_id, start_date, end_date)
        stmt = (
            select(JobApplication.status, func.count(JobApplication.id))
            .where(*conditions)
            .group_by(JobApplication.status)
        )
        rows = db.execute(stmt).all()
        return {row[0]: int(row[1]) for row in rows}

    @staticmethod
    def get_company_stats(
        db: Session,
        user_id: uuid.UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        """Return application counts and outcome breakdowns grouped by company."""
        conditions = _base_conditions(user_id, start_date, end_date)
        conditions.append(Company.user_id == user_id)

        stmt = (
            select(
                Company.id.label("company_id"),
                Company.name.label("company_name"),
                func.count(JobApplication.id).label("total_applications"),
                func.coalesce(
                    func.sum(
                        case((JobApplication.status == ApplicationStatus.INTERVIEW, 1), else_=0)
                    ),
                    0,
                ).label("interviews"),
                func.coalesce(
                    func.sum(
                        case((JobApplication.status == ApplicationStatus.SELECTED, 1), else_=0)
                    ),
                    0,
                ).label("selected"),
                func.coalesce(
                    func.sum(
                        case((JobApplication.status == ApplicationStatus.REJECTED, 1), else_=0)
                    ),
                    0,
                ).label("rejected"),
            )
            .join(Company, JobApplication.company_id == Company.id)
            .where(*conditions)
            .group_by(Company.id, Company.name)
            .order_by(func.count(JobApplication.id).desc(), Company.name.asc())
            .limit(limit)
        )
        return [dict(row) for row in db.execute(stmt).mappings().all()]

    @staticmethod
    def get_role_stats(
        db: Session,
        user_id: uuid.UUID,
        *,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 10,
    ) -> list[dict[str, object]]:
        """Return application counts and conversions grouped by normalized job role."""
        conditions = _base_conditions(user_id, start_date, end_date)
        converted_expr = _interview_converted_predicate()

        stmt = (
            select(
                func.min(JobApplication.job_title).label("role_title"),
                func.count(JobApplication.id).label("total_applications"),
                func.coalesce(
                    func.sum(case((converted_expr, 1), else_=0)),
                    0,
                ).label("interviews_reached"),
                func.coalesce(
                    func.sum(
                        case((JobApplication.status == ApplicationStatus.SELECTED, 1), else_=0)
                    ),
                    0,
                ).label("selected"),
            )
            .where(*conditions)
            .group_by(JobApplication.normalized_job_title)
            .order_by(func.count(JobApplication.id).desc(), func.min(JobApplication.job_title).asc())
            .limit(limit)
        )
        return [dict(row) for row in db.execute(stmt).mappings().all()]

    @staticmethod
    def get_follow_ups_due_items(
        db: Session,
        user_id: uuid.UUID,
        *,
        today: date,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 5,
    ) -> list[dict[str, object]]:
        """Return applications with follow-up dates due on or before today."""
        conditions = _base_conditions(user_id, start_date, end_date)
        conditions.extend(
            [
                Company.user_id == user_id,
                JobApplication.follow_up_at.is_not(None),
                JobApplication.follow_up_at <= today,
                JobApplication.status.notin_(TERMINAL_STATUSES),
            ]
        )

        stmt = (
            select(
                JobApplication.id,
                Company.name.label("company_name"),
                JobApplication.job_title,
                JobApplication.status,
                JobApplication.follow_up_at,
                JobApplication.applied_at,
            )
            .join(Company, JobApplication.company_id == Company.id)
            .where(*conditions)
            .order_by(JobApplication.follow_up_at.asc(), JobApplication.applied_at.asc())
            .limit(limit)
        )
        return [dict(row) for row in db.execute(stmt).mappings().all()]

