"""Business logic service for user-scoped Company records."""

import uuid

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.company import Company
from app.models.user import User
from app.repositories.company import CompanyRepository
from app.schemas.company import CompanyCreate, CompanyUpdate


def list_companies(
    db: Session,
    user: User,
    *,
    search: str | None = None,
) -> list[Company]:
    """List companies owned by the authenticated user."""
    return CompanyRepository.list_by_user(db, user.id, search=search)


def get_company(
    db: Session,
    user: User,
    company_id: uuid.UUID,
) -> Company:
    """Return a company owned by the authenticated user or raise 404."""
    company = CompanyRepository.get_by_id(db, user.id, company_id)
    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Company not found.",
        )
    return company


def create_company(
    db: Session,
    user: User,
    payload: CompanyCreate,
) -> Company:
    """Create a new company record for the authenticated user."""
    normalized = payload.name.lower()
    existing = CompanyRepository.get_by_normalized_name(db, user.id, normalized)
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a company record with this name.",
        )

    company = Company(
        user_id=user.id,
        name=payload.name,
        normalized_name=normalized,
        website_url=payload.website_url,
        careers_url=payload.careers_url,
        location=payload.location,
        industry=payload.industry,
        notes=payload.notes,
    )
    try:
        return CompanyRepository.save(db, company)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have a company record with this name.",
        ) from exc


def update_company(
    db: Session,
    user: User,
    company_id: uuid.UUID,
    payload: CompanyUpdate,
) -> Company:
    """Partially update a company record owned by the authenticated user."""
    company = get_company(db, user, company_id)
    updates = payload.model_dump(exclude_unset=True)

    if "name" in updates and updates["name"] is not None:
        normalized = updates["name"].lower()
        conflict = CompanyRepository.get_by_normalized_name(db, user.id, normalized)
        if conflict is not None and conflict.id != company.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="You already have another company record with this name.",
            )
        company.name = updates.pop("name")
        company.normalized_name = normalized

    for field, value in updates.items():
        setattr(company, field, value)

    try:
        return CompanyRepository.save(db, company)
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="You already have another company record with this name.",
        ) from exc


def delete_company(
    db: Session,
    user: User,
    company_id: uuid.UUID,
) -> None:
    """Delete a company record owned by the authenticated user."""
    company = get_company(db, user, company_id)
    CompanyRepository.delete(db, company)

