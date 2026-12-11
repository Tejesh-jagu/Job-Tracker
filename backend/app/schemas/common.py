"""Shared validation helpers for Pydantic schemas."""

from pydantic import BaseModel

_DANGEROUS_URI_SCHEMES = ("javascript:", "data:", "vbscript:")


def normalize_whitespace(value: str) -> str:
    """Collapse internal whitespace and strip outer spaces."""
    return " ".join(value.split())


def clean_optional_text(value: str | None) -> str | None:
    """Return stripped text or None when empty."""
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def validate_optional_http_url(value: str | None) -> str | None:
    """Validate optional URLs to allow only http:// or https:// schemes."""
    cleaned = clean_optional_text(value)
    if cleaned is None:
        return None
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise ValueError("URL must start with http:// or https://.")
    return cleaned


def validate_safe_location_or_url(value: str | None) -> str | None:
    """Allow plain locations or http/https URLs while rejecting dangerous URI schemes."""
    cleaned = clean_optional_text(value)
    if cleaned is None:
        return None
    lowered = cleaned.lower()
    if any(lowered.startswith(scheme) for scheme in _DANGEROUS_URI_SCHEMES):
        raise ValueError("Unsafe URI scheme is not permitted.")
    return cleaned


def reject_explicit_nulls(model: BaseModel, non_nullable_fields: tuple[str, ...]) -> None:
    """Reject PATCH payloads that explicitly pass null for required NOT NULL columns."""
    for field_name in non_nullable_fields:
        if field_name in model.model_fields_set and getattr(model, field_name) is None:
            raise ValueError(f"Field '{field_name}' cannot be null.")
