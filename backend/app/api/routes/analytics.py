"""Dashboard analytics API endpoints scoped strictly to the authenticated user."""

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.analytics import DashboardAnalyticsResponse
from app.services import analytics as analytics_service

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/dashboard",
    response_model=DashboardAnalyticsResponse,
    summary="Get dashboard KPIs and chart analytics",
)
def get_dashboard_analytics(
    start_date: date | None = Query(default=None, description="Filter applied_at >= start_date"),
    end_date: date | None = Query(default=None, description="Filter applied_at <= end_date"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DashboardAnalyticsResponse:
    """Compute real-time dashboard KPIs and chart series from the user's database records."""
    return analytics_service.get_dashboard_analytics(
        db,
        current_user,
        start_date=start_date,
        end_date=end_date,
    )

