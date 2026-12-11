"""Repository for user-scoped Company database queries."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.company import Company


def escape_like(term: str) -> str:
    """Escape LIKE wildcard characters in user search strings."""
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class CompanyRepository:
    """Encapsulates all Company SQLAlchemy queries scoped by user_id."""

    @staticmethod
    def list_by_user(
        db: Session,
        user_id: uuid.UUID,
        *,
        search: str | None = None,
    ) -> list[Company]:
        """Return all companies belonging to user_id, optionally filtered by name."""
        stmt = select(Company).where(Company.user_id == user_id)
        if search and search.strip():
            pattern = f"%{escape_like(search.strip())}%"
            stmt = stmt.where(Company.name.ilike(pattern, escape="\\"))
        stmt = stmt.order_by(Company.name.asc())
        return list(db.scalars(stmt).all())

    @staticmethod
    def get_by_id(
        db: Session,
        user_id: uuid.UUID,
        company_id: uuid.UUID,
    ) -> Company | None:
        """Fetch a single company only if owned by user_id."""
        stmt = select(Company).where(
            Company.id == company_id,
            Company.user_id == user_id,
        )
        return db.scalar(stmt)

    @staticmethod
    def get_by_normalized_name(
        db: Session,
        user_id: uuid.UUID,
        normalized_name: str,
    ) -> Company | None:
        """Fetch a user's company by its normalized lowercase name."""
        stmt = select(Company).where(
            Company.user_id == user_id,
            Company.normalized_name == normalized_name,
        )
        return db.scalar(stmt)

    @staticmethod
    def save(db: Session, company: Company) -> Company:
        """Persist a new or modified Company."""
        db.add(company)
        db.commit()
        db.refresh(company)
        return company

    @staticmethod
    def delete(db: Session, company: Company) -> None:
        """Delete a Company record."""
        db.delete(company)
        db.commit()

