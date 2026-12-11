"""Follow-up reminders, upcoming interviews, and recommendation engine endpoints."""

import uuid
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.reminder import (
    InsightsSummaryResponse,
    InterviewCreate,
    InterviewResponse,
    InterviewUpdate,
    ReminderCreate,
    ReminderResponse,
    ReminderUpdate,
)
from app.services import reminders as reminder_service

router = APIRouter(prefix="/reminders", tags=["Reminders & Recommendations"])


@router.get(
    "/insights",
    response_model=InsightsSummaryResponse,
    summary="Get reminders, stale applications, rates, interviews, and recommendations",
)
def get_insights(
    stale_days: int = Query(default=14, ge=1, le=365),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InsightsSummaryResponse:
    """Compute rule-based recommendations and pipeline insights from user records."""
    return reminder_service.get_insights_and_recommendations(
        db,
        current_user,
        stale_days=stale_days,
    )


@router.get(
    "/interviews",
    response_model=list[InterviewResponse],
    summary="List scheduled interviews",
)
def list_interviews(
    upcoming_only: bool = Query(default=True),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[InterviewResponse]:
    """List upcoming or all scheduled interviews owned by the authenticated user."""
    return reminder_service.list_interviews(
        db,
        current_user,
        upcoming_only=upcoming_only,
    )


@router.post(
    "/interviews",
    response_model=InterviewResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Schedule an interview round",
)
def create_interview(
    payload: InterviewCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    """Create a scheduled interview linked to a user's application."""
    return reminder_service.create_interview(db, current_user, payload)


@router.patch(
    "/interviews/{interview_id}",
    response_model=InterviewResponse,
    summary="Edit a scheduled interview",
)
def update_interview(
    interview_id: uuid.UUID,
    payload: InterviewUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InterviewResponse:
    """Update an interview owned by the authenticated user."""
    return reminder_service.update_interview(db, current_user, interview_id, payload)


@router.delete(
    "/interviews/{interview_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a scheduled interview",
)
def delete_interview(
    interview_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a scheduled interview owned by the authenticated user."""
    reminder_service.delete_interview(db, current_user, interview_id)


@router.get("", response_model=list[ReminderResponse], summary="List follow-up reminders")
def list_reminders(
    filter_mode: Literal["all", "overdue", "pending", "completed", "open"] = Query(
        default="all",
        alias="filter",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ReminderResponse]:
    """List follow-up reminders owned by the authenticated user."""
    return reminder_service.list_reminders(db, current_user, filter_mode=filter_mode)


@router.post(
    "",
    response_model=ReminderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a follow-up reminder",
)
def create_reminder(
    payload: ReminderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    """Create a follow-up reminder for one of the user's applications."""
    return reminder_service.create_reminder(db, current_user, payload)


@router.patch(
    "/{reminder_id}",
    response_model=ReminderResponse,
    summary="Edit a follow-up reminder",
)
def update_reminder(
    reminder_id: uuid.UUID,
    payload: ReminderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    """Edit an existing follow-up reminder owned by the user."""
    return reminder_service.update_reminder(db, current_user, reminder_id, payload)


@router.post(
    "/{reminder_id}/complete",
    response_model=ReminderResponse,
    summary="Mark a reminder as completed",
)
def complete_reminder(
    reminder_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ReminderResponse:
    """Mark an existing reminder as completed."""
    return reminder_service.complete_reminder(db, current_user, reminder_id)


@router.delete(
    "/{reminder_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a follow-up reminder",
)
def delete_reminder(
    reminder_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a reminder owned by the authenticated user."""
    reminder_service.delete_reminder(db, current_user, reminder_id)

