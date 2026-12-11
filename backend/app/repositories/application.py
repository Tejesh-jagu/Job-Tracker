"""Repository for user-scoped JobApplication and StatusHistory database queries."""

import math
import uuid
from datetime import date

from sqlalchemy import Select, and_, func, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.models.application import (
    ApplicationStatus,
    ApplicationStatusHistory,
    JobApplication,
    JobType,
)
from app.models.company import Company
from app.repositories.company import escape_like


class ApplicationRepository:
    """Encapsulates all JobApplication queries strictly scoped by user_id."""

    @staticmethod
    def _build_filtered_query(
        user_id: uuid.UUID,
        *,
        search: str | None = None,
        status_filter: ApplicationStatus | None = None,
        job_type_filter: JobType | None = None,
        applied_from: date | None = None,
        applied_to: date | None = None,
    ) -> Select[tuple[JobApplication]]:
        stmt = (
            select(JobApplication)
            .join(Company, JobApplication.company_id == Company.id)
            .where(
                JobApplication.user_id == user_id,
                Company.user_id == user_id,
            )
        )

        if status_filter is not None:
            stmt = stmt.where(JobApplication.status == status_filter)

        if job_type_filter is not None:
            stmt = stmt.where(JobApplication.job_type == job_type_filter)

        if applied_from is not None:
            stmt = stmt.where(JobApplication.applied_at >= applied_from)

        if applied_to is not None:
            stmt = stmt.where(JobApplication.applied_at <= applied_to)

        if search and search.strip():
            pattern = f"%{escape_like(search.strip())}%"
            stmt = stmt.where(
                or_(
                    Company.name.ilike(pattern, escape="\\"),
                    JobApplication.job_title.ilike(pattern, escape="\\"),
                )
            )

        return stmt

    @classmethod
    def list_by_user(
        cls,
        db: Session,
        user_id: uuid.UUID,
        *,
        search: str | None = None,
        status_filter: ApplicationStatus | None = None,
        job_type_filter: JobType | None = None,
        applied_from: date | None = None,
        applied_to: date | None = None,
        sort: str = "applied_desc",
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[JobApplication], int, int]:
        """Return paginated applications owned by user_id."""
        base_stmt = cls._build_filtered_query(
            user_id,
            search=search,
            status_filter=status_filter,
            job_type_filter=job_type_filter,
            applied_from=applied_from,
            applied_to=applied_to,
        )

        total = db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1

        items_stmt = base_stmt.options(joinedload(JobApplication.company))
        if sort == "applied_asc":
            items_stmt = items_stmt.order_by(
                JobApplication.applied_at.asc(),
                JobApplication.created_at.asc(),
            )
        else:
            items_stmt = items_stmt.order_by(
                JobApplication.applied_at.desc(),
                JobApplication.created_at.desc(),
            )

        offset = (page - 1) * page_size
        items = list(db.scalars(items_stmt.offset(offset).limit(page_size)).all())
        return items, total, total_pages

    @staticmethod
    def get_by_id(
        db: Session,
        user_id: uuid.UUID,
        application_id: uuid.UUID,
        *,
        include_history: bool = False,
    ) -> JobApplication | None:
        """Fetch a single job application only if owned by user_id."""
        stmt = (
            select(JobApplication)
            .options(joinedload(JobApplication.company))
            .where(
                JobApplication.id == application_id,
                JobApplication.user_id == user_id,
            )
        )
        if include_history:
            stmt = stmt.options(selectinload(JobApplication.status_history))

        return db.scalar(stmt)

    @staticmethod
    def find_potential_duplicates(
        db: Session,
        user_id: uuid.UUID,
        *,
        company_id: uuid.UUID | None = None,
        normalized_company_name: str | None = None,
        normalized_job_title: str | None = None,
        job_url: str | None = None,
        exclude_application_id: uuid.UUID | None = None,
    ) -> list[JobApplication]:
        """Find existing user applications matching company+title or job_url."""
        conditions = []

        if normalized_job_title and company_id is not None:
            conditions.append(
                and_(
                    JobApplication.company_id == company_id,
                    JobApplication.normalized_job_title == normalized_job_title,
                )
            )
        elif normalized_job_title and normalized_company_name:
            conditions.append(
                and_(
                    Company.normalized_name == normalized_company_name,
                    JobApplication.normalized_job_title == normalized_job_title,
                )
            )

        if job_url:
            conditions.append(JobApplication.job_url == job_url)

        if not conditions:
            return []

        stmt = (
            select(JobApplication)
            .join(Company, JobApplication.company_id == Company.id)
            .options(joinedload(JobApplication.company))
            .where(
                JobApplication.user_id == user_id,
                Company.user_id == user_id,
                or_(*conditions),
            )
            .order_by(JobApplication.applied_at.desc(), JobApplication.created_at.desc())
        )
        if exclude_application_id is not None:
            stmt = stmt.where(JobApplication.id != exclude_application_id)

        return list(db.scalars(stmt).all())

    @staticmethod
    def create_with_history(
        db: Session,
        application: JobApplication,
        initial_history: ApplicationStatusHistory,
    ) -> JobApplication:
        """Persist a new job application and its initial status history entry atomically."""
        db.add(application)
        db.flush()
        initial_history.application_id = application.id
        db.add(initial_history)
        db.commit()
        db.refresh(application)
        return application

    @staticmethod
    def update_with_optional_history(
        db: Session,
        application: JobApplication,
        history_entry: ApplicationStatusHistory | None = None,
    ) -> JobApplication:
        """Persist updates to an application and optionally append a status history row."""
        db.add(application)
        if history_entry is not None:
            db.add(history_entry)
        db.commit()
        db.refresh(application)
        return application

    @staticmethod
    def delete(db: Session, application: JobApplication) -> None:
        """Delete an application owned by the user."""
        db.delete(application)
        db.commit()

