"""Pydantic schemas for user-scoped company records."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.common import (
    clean_optional_text,
    normalize_whitespace,
    reject_explicit_nulls,
    validate_optional_http_url,
)


class CompanyCreate(BaseModel):
    """Payload to create a company record."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=160)
    website_url: str | None = Field(default=None, max_length=2048)
    careers_url: str | None = Field(default=None, max_length=2048)
    location: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Company name is required.")
        return normalize_whitespace(value)

    @field_validator("website_url", "careers_url", mode="before")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_http_url(value)

    @field_validator("location", "industry", "notes", mode="before")
    @classmethod
    def validate_optional_fields(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "CompanyUpdate":
        reject_explicit_nulls(self, ("name",))
        return self


class CompanyUpdate(BaseModel):
    """Partial update payload for a company record."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=160)
    website_url: str | None = Field(default=None, max_length=2048)
    careers_url: str | None = Field(default=None, max_length=2048)
    location: str | None = Field(default=None, max_length=160)
    industry: str | None = Field(default=None, max_length=120)
    notes: str | None = Field(default=None, max_length=5000)

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not isinstance(value, str) or not value.strip():
            raise ValueError("Company name cannot be blank.")
        return normalize_whitespace(value)

    @field_validator("website_url", "careers_url", mode="before")
    @classmethod
    def validate_urls(cls, value: str | None) -> str | None:
        return validate_optional_http_url(value)

    @field_validator("location", "industry", "notes", mode="before")
    @classmethod
    def validate_optional_fields(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @model_validator(mode="after")
    def reject_null_required_fields(self) -> "CompanyUpdate":
        reject_explicit_nulls(self, ("name",))
        return self


class CompanySummary(BaseModel):
    """Compact company reference embedded in application responses."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    website_url: str | None
    careers_url: str | None
    location: str | None
    industry: str | None


class CompanyResponse(CompanySummary):
    """Full company record response."""

    notes: str | None
    created_at: datetime
    updated_at: datetime

