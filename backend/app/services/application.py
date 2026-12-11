"""Business logic service for job applications, duplicates, and status history."""

import uuid
from datetime import UTC, date, datetime

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.application import (
    ApplicationStatus,
    ApplicationStatusHistory,
    JobApplication,
    JobType,
)
from app.models.company import Company
from app.models.user import User
from app.repositories.application import ApplicationRepository
from app.repositories.company import CompanyRepository
from app.schemas.application import (
    DuplicateApplicationMatch,
    DuplicateCheckResponse,
    JobApplicationCreate,
    JobApplicationResponse,
    JobApplicationUpdate,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _resolve_company(
    db: Session,
    user: User,
    payload: JobApplicationCreate,
) -> Company:
    """Resolve an existing company or create one inline for the authenticated user."""
    if payload.company_id is not None:
        company = CompanyRepository.get_by_id(db, user.id, payload.company_id)
        if company is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Company not found.",
            )
        return company

    assert payload.company_name is not None
    normalized = payload.company_name.lower()
    company = CompanyRepository.get_by_normalized_name(db, user.id, normalized)
    if company is not None:
        if payload.company_careers_url and not company.careers_url:
            company.careers_url = payload.company_careers_url
            company = CompanyRepository.save(db, company)
        return company

    new_company = Company(
        user_id=user.id,
        name=payload.company_name,
        normalized_name=normalized,
        careers_url=payload.company_careers_url or payload.career_url,
        location=payload.location,
    )
    return CompanyRepository.save(db, new_company)


def detect_duplicate_applications(
    db: Session,
    user: User,
    *,
    company_id: uuid.UUID | None = None,
    company_name: str | None = None,
    job_title: str | None = None,
    job_url: str | None = None,
    exclude_application_id: uuid.UUID | None = None,
) -> DuplicateCheckResponse:
    """Detect existing user applications with matching company+title or job_url."""
    normalized_company = " ".join(company_name.split()).lower() if company_name and company_name.strip() else None
    normalized_title = " ".join(job_title.split()).lower() if job_title and job_title.strip() else None
    cleaned_url = job_url.strip() if job_url and job_url.strip() else None

    candidates = ApplicationRepository.find_potential_duplicates(
        db,
        user.id,
        company_id=company_id,
        normalized_company_name=normalized_company,
        normalized_job_title=normalized_title,
        job_url=cleaned_url,
        exclude_application_id=exclude_application_id,
    )

    matches: list[DuplicateApplicationMatch] = []
    for candidate in candidates:
        title_match = (
            normalized_title is not None
            and candidate.normalized_job_title == normalized_title
            and (
                (company_id is not None and candidate.company_id == company_id)
                or (normalized_company is not None and candidate.company.normalized_name == normalized_company)
            )
        )
        url_match = cleaned_url is not None and candidate.job_url == cleaned_url

        if title_match and url_match:
            reason = "Matching company, job title, and job description URL"
        elif url_match:
            reason = "Matching job description URL"
        else:
            reason = "Matching company and job title"

        matches.append(
            DuplicateApplicationMatch(
                id=candidate.id,
                company_name=candidate.company.name,
                job_title=candidate.job_title,
                status=candidate.status,
                applied_at=candidate.applied_at,
                job_url=candidate.job_url,
                match_reason=reason,
            )
        )

    return DuplicateCheckResponse(has_duplicates=len(matches) > 0, matches=matches)


def list_applications(
    db: Session,
    user: User,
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
    """List paginated, filtered, sorted applications owned by user."""
    if applied_from is not None and applied_to is not None and applied_to < applied_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="End date must be on or after start date.",
        )

    return ApplicationRepository.list_by_user(
        db,
        user.id,
        search=search,
        status_filter=status_filter,
        job_type_filter=job_type_filter,
        applied_from=applied_from,
        applied_to=applied_to,
        sort=sort,
        page=page,
        page_size=page_size,
    )


def get_application_detail(
    db: Session,
    user: User,
    application_id: uuid.UUID,
) -> JobApplication:
    """Return a single job application with status history, scoped strictly to user."""
    application = ApplicationRepository.get_by_id(
        db,
        user.id,
        application_id,
        include_history=True,
    )
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job application not found.",
        )
    return application


def create_application(
    db: Session,
    user: User,
    payload: JobApplicationCreate,
) -> JobApplicationResponse:
    """Create a job application, record initial status history, and report any duplicates."""
    company = _resolve_company(db, user, payload)

    duplicates = detect_duplicate_applications(
        db,
        user,
        company_id=company.id,
        company_name=company.name,
        job_title=payload.job_title,
        job_url=payload.job_url,
    )

    applied_at = payload.applied_at or date.today()
    career_url = payload.career_url or company.careers_url

    application = JobApplication(
        user_id=user.id,
        company_id=company.id,
        job_title=payload.job_title,
        normalized_job_title=payload.job_title.lower(),
        status=payload.status,
        job_type=payload.job_type,
        work_mode=payload.work_mode,
        location=payload.location,
        salary_min=payload.salary_min,
        salary_max=payload.salary_max,
        currency=payload.currency,
        career_url=career_url,
        job_url=payload.job_url,
        resume_version=payload.resume_version,
        applied_at=applied_at,
        follow_up_at=payload.follow_up_at,
        notes=payload.notes,
    )
    initial_history = ApplicationStatusHistory(
        application_id=uuid.uuid4(),  # replaced after flush inside repository
        user_id=user.id,
        from_status=None,
        to_status=payload.status,
        note=payload.status_note or "Application created",
        changed_at=_utc_now(),
    )

    saved = ApplicationRepository.create_with_history(db, application, initial_history)
    saved_with_company = ApplicationRepository.get_by_id(db, user.id, saved.id)
    assert saved_with_company is not None

    response = JobApplicationResponse.model_validate(saved_with_company)
    response.potential_duplicates = duplicates.matches
    return response


def update_application(
    db: Session,
    user: User,
    application_id: uuid.UUID,
    payload: JobApplicationUpdate,
) -> JobApplication:
    """Update a user's job application and record status history if status changed."""
    application = ApplicationRepository.get_by_id(db, user.id, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job application not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    status_note = updates.pop("status_note", None)

    if "company_id" in updates:
        if updates["company_id"] is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="company_id cannot be null.",
            )
        company = CompanyRepository.get_by_id(db, user.id, updates["company_id"])
        if company is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Company not found.",
            )

    next_min = updates.get("salary_min", application.salary_min)
    next_max = updates.get("salary_max", application.salary_max)
    if next_min is not None and next_max is not None and next_max < next_min:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Maximum salary must be greater than or equal to minimum salary.",
        )

    previous_status = application.status

    if "job_title" in updates and updates["job_title"] is not None:
        application.job_title = updates.pop("job_title")
        application.normalized_job_title = application.job_title.lower()

    for field, value in updates.items():
        setattr(application, field, value)

    history_entry: ApplicationStatusHistory | None = None
    if "status" in updates and application.status != previous_status:
        history_entry = ApplicationStatusHistory(
            application_id=application.id,
            user_id=user.id,
            from_status=previous_status,
            to_status=application.status,
            note=status_note,
            changed_at=_utc_now(),
        )

    updated = ApplicationRepository.update_with_optional_history(
        db,
        application,
        history_entry=history_entry,
    )
    reloaded = ApplicationRepository.get_by_id(
        db,
        user.id,
        updated.id,
        include_history=True,
    )
    assert reloaded is not None
    return reloaded


def delete_application(
    db: Session,
    user: User,
    application_id: uuid.UUID,
) -> None:
    """Delete a job application owned by the authenticated user."""
    application = ApplicationRepository.get_by_id(db, user.id, application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job application not found.",
        )
    ApplicationRepository.delete(db, application)
