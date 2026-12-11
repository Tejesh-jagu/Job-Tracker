"""Pydantic schemas for reminders, interviews, stale applications, and recommendations."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.application import ApplicationStatus
from app.schemas.analytics import ActivityPoint
from app.schemas.common import (
    clean_optional_text,
    normalize_whitespace,
    reject_explicit_nulls,
    validate_safe_location_or_url,
)

ReminderType = Literal["follow_up", "interview_prep", "check_in", "thank_you", "custom"]
ReminderStatus = Literal["pending", "overdue", "completed"]
InterviewStatus = Literal["scheduled", "completed", "cancelled"]


class ReminderCreate(BaseModel):
    """Payload to create a follow-up reminder for a user's application."""

    model_config = ConfigDict(extra="forbid")

    application_id: uuid.UUID
    title: str = Field(..., min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    reminder_type: ReminderType = "follow_up"
    due_at: datetime

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Reminder title is required.")
        return normalize_whitespace(value)

    @field_validator("note", mode="before")
    @classmethod
    def validate_note(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "ReminderUpdate":
        reject_explicit_nulls(self, ("title", "reminder_type", "due_at", "status"))
        return self


class ReminderUpdate(BaseModel):
    """Partial update payload for an existing reminder."""

    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(default=None, min_length=1, max_length=200)
    note: str | None = Field(default=None, max_length=2000)
    reminder_type: ReminderType | None = None
    due_at: datetime | None = None
    status: ReminderStatus | None = None

    @field_validator("title", mode="before")
    @classmethod
    def validate_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Reminder title cannot be blank.")
        return normalize_whitespace(value)

    @field_validator("note", mode="before")
    @classmethod
    def validate_note(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "ReminderUpdate":
        reject_explicit_nulls(self, ("title", "reminder_type", "due_at", "status"))
        return self


class ReminderResponse(BaseModel):
    """Serialized follow-up reminder with linked application context."""

    id: uuid.UUID
    application_id: uuid.UUID
    company_name: str
    job_title: str
    application_status: ApplicationStatus
    title: str
    note: str | None
    reminder_type: str
    due_at: datetime
    status: ReminderStatus
    is_overdue: bool
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class InterviewCreate(BaseModel):
    """Payload to schedule an interview round for an application."""

    model_config = ConfigDict(extra="forbid")

    application_id: uuid.UUID
    round_name: str = Field(..., min_length=1, max_length=120)
    scheduled_at: datetime
    location_or_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("round_name", mode="before")
    @classmethod
    def validate_round_name(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Interview round name is required.")
        return normalize_whitespace(value)

    @field_validator("location_or_url", mode="before")
    @classmethod
    def validate_location(cls, value: str | None) -> str | None:
        return validate_safe_location_or_url(value)

    @field_validator("notes", mode="before")
    @classmethod
    def validate_optional(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class InterviewUpdate(BaseModel):
    """Partial update payload for a scheduled interview."""

    model_config = ConfigDict(extra="forbid")

    round_name: str | None = Field(default=None, min_length=1, max_length=120)
    scheduled_at: datetime | None = None
    location_or_url: str | None = Field(default=None, max_length=500)
    notes: str | None = Field(default=None, max_length=2000)
    status: InterviewStatus | None = None

    @field_validator("round_name", mode="before")
    @classmethod
    def validate_round_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Interview round name cannot be blank.")
        return normalize_whitespace(value)

    @field_validator("location_or_url", mode="before")
    @classmethod
    def validate_location(cls, value: str | None) -> str | None:
        return validate_safe_location_or_url(value)

    @field_validator("notes", mode="before")
    @classmethod
    def validate_optional_notes(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "InterviewUpdate":
        reject_explicit_nulls(self, ("round_name", "scheduled_at", "status"))
        return self


class InterviewResponse(BaseModel):
    """Serialized scheduled interview with application context."""

    id: uuid.UUID
    application_id: uuid.UUID
    company_name: str
    job_title: str
    application_status: ApplicationStatus
    round_name: str
    scheduled_at: datetime
    location_or_url: str | None
    notes: str | None
    status: InterviewStatus
    created_at: datetime


class StaleApplicationItem(BaseModel):
    """Active application without updates for at least stale_days."""

    id: uuid.UUID
    company_name: str
    job_title: str
    status: ApplicationStatus
    applied_at: date
    last_updated_at: datetime
    days_without_update: int
    has_open_reminder: bool


class JobTitleOutcomeItem(BaseModel):
    """Comparison of outcomes grouped by job title."""

    role_title: str
    total_applications: int
    interviews_reached: int
    selected_count: int
    rejected_count: int
    interview_rate: float
    selection_rate: float


class OutcomeRatesSummary(BaseModel):
    """User-level interview and selection conversion metrics."""

    total_applications: int
    interview_count: int
    selection_count: int
    interview_rate: float
    selection_rate: float
    interview_to_selection_rate: float


class ActionRecommendation(BaseModel):
    """Rule-based actionable recommendation generated from real user records."""

    id: str
    rule_code: str
    priority: Literal["high", "medium", "low"]
    title: str
    reason: str
    suggested_action: str
    application_id: uuid.UUID | None = None
    reminder_id: uuid.UUID | None = None
    company_name: str | None = None
    job_title: str | None = None


class InsightsSummaryResponse(BaseModel):
    """Complete reminders, stale applications, interviews, rates, and recommendations payload."""

    stale_days: int
    overdue_reminders: list[ReminderResponse]
    upcoming_reminders: list[ReminderResponse]
    stale_applications: list[StaleApplicationItem]
    upcoming_interviews: list[InterviewResponse]
    weekly_activity: list[ActivityPoint]
    rates: OutcomeRatesSummary
    job_title_comparison: list[JobTitleOutcomeItem]
    recommendations: list[ActionRecommendation]

