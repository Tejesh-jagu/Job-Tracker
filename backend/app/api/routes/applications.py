"""Job application management endpoints scoped strictly to the authenticated user."""

import uuid
from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.application import ApplicationStatus, JobType
from app.models.user import User
from app.schemas.application import (
    DuplicateCheckResponse,
    JobApplicationCreate,
    JobApplicationDetailResponse,
    JobApplicationListResponse,
    JobApplicationResponse,
    JobApplicationUpdate,
)
from app.services import application as application_service

router = APIRouter(prefix="/applications", tags=["Applications"])


@router.get("", response_model=JobApplicationListResponse, summary="List job applications")
def list_applications(
    q: str | None = Query(default=None, max_length=160, description="Search company or job title"),
    status_filter: ApplicationStatus | None = Query(default=None, alias="status"),
    job_type: JobType | None = Query(default=None),
    applied_from: date | None = Query(default=None),
    applied_to: date | None = Query(default=None),
    sort: Literal["applied_desc", "applied_asc"] = Query(default="applied_desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobApplicationListResponse:
    """Search, filter, sort, and paginate applications owned by the authenticated user."""
    items, total, total_pages = application_service.list_applications(
        db,
        current_user,
        search=q,
        status_filter=status_filter,
        job_type_filter=job_type,
        applied_from=applied_from,
        applied_to=applied_to,
        sort=sort,
        page=page,
        page_size=page_size,
    )
    return JobApplicationListResponse(
        items=[JobApplicationResponse.model_validate(item) for item in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


@router.get(
    "/duplicates",
    response_model=DuplicateCheckResponse,
    summary="Detect possible duplicate job applications",
)
def check_duplicates(
    company_id: uuid.UUID | None = Query(default=None),
    company_name: str | None = Query(default=None, max_length=160),
    job_title: str | None = Query(default=None, max_length=160),
    job_url: str | None = Query(default=None, max_length=2048),
    exclude_application_id: uuid.UUID | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DuplicateCheckResponse:
    """Detect existing user applications with matching company+title or job description URL."""
    return application_service.detect_duplicate_applications(
        db,
        current_user,
        company_id=company_id,
        company_name=company_name,
        job_title=job_title,
        job_url=job_url,
        exclude_application_id=exclude_application_id,
    )


@router.post(
    "",
    response_model=JobApplicationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a job application",
)
def create_application(
    payload: JobApplicationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobApplicationResponse:
    """Create a job application for the authenticated user and record initial status history."""
    return application_service.create_application(db, current_user, payload)


@router.get(
    "/{application_id}",
    response_model=JobApplicationDetailResponse,
    summary="View application details and status history",
)
def get_application(
    application_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobApplicationDetailResponse:
    """Return full details and status history for a user's application."""
    application = application_service.get_application_detail(db, current_user, application_id)
    return JobApplicationDetailResponse.model_validate(application)


@router.patch(
    "/{application_id}",
    response_model=JobApplicationDetailResponse,
    summary="Edit a job application",
)
def update_application(
    application_id: uuid.UUID,
    payload: JobApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JobApplicationDetailResponse:
    """Update application fields and append a status history record when status changes."""
    application = application_service.update_application(
        db,
        current_user,
        application_id,
        payload,
    )
    return JobApplicationDetailResponse.model_validate(application)


@router.delete(
    "/{application_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a job application",
)
def delete_application(
    application_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a job application owned by the authenticated user."""
    application_service.delete_application(db, current_user, application_id)

