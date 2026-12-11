"""Pydantic schemas for job applications, status history, and duplicate detection."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models.application import ApplicationStatus, JobType, WorkMode
from app.schemas.common import (
    clean_optional_text,
    normalize_whitespace,
    reject_explicit_nulls,
    validate_optional_http_url,
)
from app.schemas.company import CompanySummary


class JobApplicationCreate(BaseModel):
    """Payload to create a job application (by existing company_id or company_name)."""

    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID | None = None
    company_name: str | None = Field(default=None, min_length=1, max_length=160)
    company_careers_url: str | None = Field(default=None, max_length=2048)
    job_title: str = Field(..., min_length=1, max_length=160)
    status: ApplicationStatus = ApplicationStatus.APPLIED
    job_type: JobType = JobType.FULL_TIME
    work_mode: WorkMode = WorkMode.REMOTE
    location: str | None = Field(default=None, max_length=160)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    currency: str = Field(default="USD", min_length=3, max_length=8)
    career_url: str | None = Field(default=None, max_length=2048)
    job_url: str | None = Field(default=None, max_length=2048)
    resume_version: str | None = Field(default=None, max_length=120)
    applied_at: date | None = None
    follow_up_at: date | None = None
    notes: str | None = Field(default=None, max_length=10000)
    status_note: str | None = Field(default=None, max_length=500)

    @field_validator("job_title", mode="before")
    @classmethod
    def validate_job_title(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Job title is required.")
        return normalize_whitespace(value)

    @field_validator("company_name", mode="before")
    @classmethod
    def validate_company_name(cls, value: str | None) -> str | None:
        cleaned = clean_optional_text(value)
        return normalize_whitespace(cleaned) if cleaned else None

    @field_validator("location", "resume_version", "notes", "status_note", mode="before")
    @classmethod
    def validate_optional_fields(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            return "USD"
        return value.strip().upper()

    @field_validator("company_careers_url", "career_url", "job_url", mode="before")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_http_url(value)

    @model_validator(mode="after")
    def validate_company_and_salary(self) -> "JobApplicationCreate":
        if self.company_id is None and self.company_name is None:
            raise ValueError("Either company_id or company_name must be provided.")
        if (
            self.salary_min is not None
            and self.salary_max is not None
            and self.salary_max < self.salary_min
        ):
            raise ValueError("Maximum salary must be greater than or equal to minimum salary.")
        return self


class JobApplicationUpdate(BaseModel):
    """Partial update payload for an existing job application."""

    model_config = ConfigDict(extra="forbid")

    company_id: uuid.UUID | None = None
    job_title: str | None = Field(default=None, min_length=1, max_length=160)
    status: ApplicationStatus | None = None
    job_type: JobType | None = None
    work_mode: WorkMode | None = None
    location: str | None = Field(default=None, max_length=160)
    salary_min: int | None = Field(default=None, ge=0)
    salary_max: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=8)
    career_url: str | None = Field(default=None, max_length=2048)
    job_url: str | None = Field(default=None, max_length=2048)
    resume_version: str | None = Field(default=None, max_length=120)
    applied_at: date | None = None
    follow_up_at: date | None = None
    notes: str | None = Field(default=None, max_length=10000)
    status_note: str | None = Field(default=None, max_length=500)

    @field_validator("job_title", mode="before")
    @classmethod
    def validate_job_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Job title cannot be blank.")
        return normalize_whitespace(value)

    @field_validator("location", "resume_version", "notes", "status_note", mode="before")
    @classmethod
    def validate_optional_fields(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("currency", mode="before")
    @classmethod
    def normalize_currency(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip().upper()
        if len(cleaned) < 3:
            raise ValueError("Currency code must be at least 3 characters.")
        return cleaned

    @field_validator("career_url", "job_url", mode="before")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_http_url(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "JobApplicationUpdate":
        reject_explicit_nulls(
            self,
            (
                "company_id",
                "job_title",
                "status",
                "job_type",
                "work_mode",
                "currency",
                "applied_at",
            ),
        )
        return self


class StatusHistoryResponse(BaseModel):
    """Serialized status history entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    application_id: uuid.UUID
    from_status: ApplicationStatus | None
    to_status: ApplicationStatus
    note: str | None
    changed_at: datetime


class DuplicateApplicationMatch(BaseModel):
    """Existing application flagged as a possible duplicate."""

    id: uuid.UUID
    company_name: str
    job_title: str
    status: ApplicationStatus
    applied_at: date
    job_url: str | None
    match_reason: str


class DuplicateCheckResponse(BaseModel):
    """Response for live duplicate application detection."""

    has_duplicates: bool
    matches: list[DuplicateApplicationMatch]


class JobApplicationResponse(BaseModel):
    """Serialized job application with embedded company summary."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    company: CompanySummary
    job_title: str
    status: ApplicationStatus
    job_type: JobType
    work_mode: WorkMode
    location: str | None
    salary_min: int | None
    salary_max: int | None
    currency: str
    career_url: str | None
    job_url: str | None
    resume_version: str | None
    applied_at: date
    follow_up_at: date | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    potential_duplicates: list[DuplicateApplicationMatch] = []


class JobApplicationDetailResponse(JobApplicationResponse):
    """Detailed job application response including chronological status history."""

    status_history: list[StatusHistoryResponse] = []


class JobApplicationListResponse(BaseModel):
    """Paginated list of job applications."""

    items: list[JobApplicationResponse]
    total: int
    page: int
    page_size: int
    total_pages: int
