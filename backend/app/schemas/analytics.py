"""Pydantic schemas for dashboard statistics and Recharts analytics series."""

import uuid
from datetime import date

from pydantic import BaseModel

from app.models.application import ApplicationStatus


class DashboardStats(BaseModel):
    """Top-level KPI summary metrics for the authenticated user."""

    total_applications: int
    applications_this_month: int
    under_review: int
    interviews: int
    selected: int
    rejected: int
    follow_ups_due: int
    interview_conversion_rate: float


class ActivityPoint(BaseModel):
    """Application count bucket for weekly or monthly activity charts."""

    period: str
    label: str
    count: int


class StatusDistributionItem(BaseModel):
    """Application count and share for each application status."""

    status: ApplicationStatus
    count: int
    percentage: float


class ConversionTrendPoint(BaseModel):
    """Monthly interview conversion rate data point."""

    period: str
    label: str
    total_applications: int
    interviews_reached: int
    conversion_rate: float


class CompanyStatItem(BaseModel):
    """Aggregated application outcomes grouped by company."""

    company_id: uuid.UUID
    company_name: str
    total_applications: int
    interviews: int
    selected: int
    rejected: int


class RoleStatItem(BaseModel):
    """Aggregated application statistics grouped by normalized job role."""

    role_title: str
    total_applications: int
    interviews_reached: int
    selected: int


class FollowUpDueItem(BaseModel):
    """Actionable application with a due or overdue follow-up date."""

    id: uuid.UUID
    company_name: str
    job_title: str
    status: ApplicationStatus
    follow_up_at: date
    applied_at: date


class DashboardAnalyticsResponse(BaseModel):
    """Complete dashboard KPI and chart dataset computed from user DB records."""

    start_date: date | None
    end_date: date | None
    stats: DashboardStats
    weekly_activity: list[ActivityPoint]
    monthly_activity: list[ActivityPoint]
    status_distribution: list[StatusDistributionItem]
    interview_conversion_trend: list[ConversionTrendPoint]
    company_stats: list[CompanyStatItem]
    role_stats: list[RoleStatItem]
    follow_ups_due_items: list[FollowUpDueItem]

