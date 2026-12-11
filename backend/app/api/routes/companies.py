"""Company management endpoints scoped strictly to the authenticated user."""

import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.company import CompanyCreate, CompanyResponse, CompanyUpdate
from app.services import company as company_service

router = APIRouter(prefix="/companies", tags=["Companies"])


@router.get("", response_model=list[CompanyResponse], summary="List user companies")
def list_companies(
    q: str | None = Query(default=None, max_length=160, description="Search by company name"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[CompanyResponse]:
    """List all company records belonging to the authenticated user."""
    companies = company_service.list_companies(db, current_user, search=q)
    return [CompanyResponse.model_validate(c) for c in companies]


@router.post(
    "",
    response_model=CompanyResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a company record",
)
def create_company(
    payload: CompanyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    """Create a new company record owned by the authenticated user."""
    company = company_service.create_company(db, current_user, payload)
    return CompanyResponse.model_validate(company)


@router.get("/{company_id}", response_model=CompanyResponse, summary="Get company details")
def get_company(
    company_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    """Retrieve a single company record owned by the authenticated user."""
    company = company_service.get_company(db, current_user, company_id)
    return CompanyResponse.model_validate(company)


@router.patch("/{company_id}", response_model=CompanyResponse, summary="Update a company record")
def update_company(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CompanyResponse:
    """Update a company record owned by the authenticated user."""
    company = company_service.update_company(db, current_user, company_id, payload)
    return CompanyResponse.model_validate(company)


@router.delete(
    "/{company_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a company record",
)
def delete_company(
    company_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> None:
    """Delete a company record owned by the authenticated user."""
    company_service.delete_company(db, current_user, company_id)

