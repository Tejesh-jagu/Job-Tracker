"""Analytics service aggregating dashboard KPIs and chart series from PostgreSQL."""

from collections import defaultdict
from datetime import date, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.application import ApplicationStatus
from app.models.user import User
from app.repositories.analytics import AnalyticsRepository
from app.schemas.analytics import (
    ActivityPoint,
    CompanyStatItem,
    ConversionTrendPoint,
    DashboardAnalyticsResponse,
    DashboardStats,
    FollowUpDueItem,
    RoleStatItem,
    StatusDistributionItem,
)


def _month_bounds(ref: date) -> tuple[date, date]:
    month_start = ref.replace(day=1)
    if ref.month == 12:
        next_month = ref.replace(year=ref.year + 1, month=1, day=1)
    else:
        next_month = ref.replace(month=ref.month + 1, day=1)
    return month_start, next_month - timedelta(days=1)


def _add_months(month_start: date, offset: int) -> date:
    total_months = (month_start.year * 12 + (month_start.month - 1)) + offset
    year = total_months // 12
    month = (total_months % 12) + 1
    return date(year, month, 1)


def _build_weekly_series(
    daily_rows: list[tuple[date, int, int]],
    *,
    today: date,
    start_date: date | None,
    end_date: date | None,
) -> list[ActivityPoint]:
    weekly_totals: dict[date, int] = defaultdict(int)
    for applied_at, total_count, _ in daily_rows:
        week_start = applied_at - timedelta(days=applied_at.weekday())
        weekly_totals[week_start] += total_count

    effective_end = end_date or today
    end_week = effective_end - timedelta(days=effective_end.weekday())

    if start_date is not None:
        start_week = start_date - timedelta(days=start_date.weekday())
    else:
        default_start_week = end_week - timedelta(weeks=11)
        earliest_data_week = min(weekly_totals.keys()) if weekly_totals else default_start_week
        start_week = max(default_start_week, earliest_data_week) if not weekly_totals else default_start_week
        # Cap at 12 recent weeks by default unless user explicitly filters a range.
        start_week = default_start_week

    points: list[ActivityPoint] = []
    cursor = start_week
    # Guard against excessively huge ranges (> 104 weeks)
    if (end_week - cursor).days > 104 * 7:
        cursor = end_week - timedelta(weeks=103)

    while cursor <= end_week:
        points.append(
            ActivityPoint(
                period=cursor.isoformat(),
                label=cursor.strftime("%b %d"),
                count=weekly_totals.get(cursor, 0),
            )
        )
        cursor += timedelta(weeks=1)
    return points


def _build_monthly_series(
    daily_rows: list[tuple[date, int, int]],
    *,
    today: date,
    start_date: date | None,
    end_date: date | None,
) -> tuple[list[ActivityPoint], list[ConversionTrendPoint]]:
    monthly_totals: dict[date, int] = defaultdict(int)
    monthly_converted: dict[date, int] = defaultdict(int)

    for applied_at, total_count, converted_count in daily_rows:
        month_key = applied_at.replace(day=1)
        monthly_totals[month_key] += total_count
        monthly_converted[month_key] += converted_count

    effective_end = (end_date or today).replace(day=1)
    if start_date is not None:
        start_month = start_date.replace(day=1)
    else:
        start_month = _add_months(effective_end, -5)

    # Cap at 24 months max
    earliest_allowed = _add_months(effective_end, -23)
    if start_month < earliest_allowed:
        start_month = earliest_allowed

    activity_points: list[ActivityPoint] = []
    conversion_points: list[ConversionTrendPoint] = []
    cursor = start_month

    while cursor <= effective_end:
        total = monthly_totals.get(cursor, 0)
        converted = monthly_converted.get(cursor, 0)
        rate = round((converted / total) * 100, 1) if total > 0 else 0.0
        label = cursor.strftime("%b %Y")
        period = cursor.strftime("%Y-%m")

        activity_points.append(ActivityPoint(period=period, label=label, count=total))
        conversion_points.append(
            ConversionTrendPoint(
                period=period,
                label=label,
                total_applications=total,
                interviews_reached=converted,
                conversion_rate=rate,
            )
        )
        cursor = _add_months(cursor, 1)

    return activity_points, conversion_points


def get_dashboard_analytics(
    db: Session,
    user: User,
    *,
    start_date: date | None = None,
    end_date: date | None = None,
    today: date | None = None,
) -> DashboardAnalyticsResponse:
    """Aggregate real dashboard KPIs and chart datasets for the authenticated user."""
    if start_date is not None and end_date is not None and end_date < start_date:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="End date must be on or after start date.",
        )

    ref_today = today or date.today()
    month_start, month_end = _month_bounds(ref_today)

    counts = AnalyticsRepository.get_summary_counts(
        db,
        user.id,
        today=ref_today,
        month_start=month_start,
        month_end=month_end,
        start_date=start_date,
        end_date=end_date,
    )

    total_apps = counts["total_applications"]
    converted_apps = counts["interviews_converted"]
    conversion_rate = round((converted_apps / total_apps) * 100, 1) if total_apps > 0 else 0.0

    stats = DashboardStats(
        total_applications=total_apps,
        applications_this_month=counts["applications_this_month"],
        under_review=counts["under_review"],
        interviews=counts["interviews"],
        selected=counts["selected"],
        rejected=counts["rejected"],
        follow_ups_due=counts["follow_ups_due"],
        interview_conversion_rate=conversion_rate,
    )

    daily_rows = AnalyticsRepository.get_daily_activity_and_conversions(
        db,
        user.id,
        start_date=start_date,
        end_date=end_date,
    )
    weekly_activity = _build_weekly_series(
        daily_rows,
        today=ref_today,
        start_date=start_date,
        end_date=end_date,
    )
    monthly_activity, conversion_trend = _build_monthly_series(
        daily_rows,
        today=ref_today,
        start_date=start_date,
        end_date=end_date,
    )

    status_counts = AnalyticsRepository.get_status_counts(
        db,
        user.id,
        start_date=start_date,
        end_date=end_date,
    )
    status_distribution = [
        StatusDistributionItem(
            status=st,
            count=status_counts.get(st, 0),
            percentage=round((status_counts.get(st, 0) / total_apps) * 100, 1)
            if total_apps > 0
            else 0.0,
        )
        for st in ApplicationStatus
    ]

    company_rows = AnalyticsRepository.get_company_stats(
        db,
        user.id,
        start_date=start_date,
        end_date=end_date,
    )
    company_stats = [
        CompanyStatItem(
            company_id=row["company_id"],
            company_name=str(row["company_name"]),
            total_applications=int(row["total_applications"]),
            interviews=int(row["interviews"]),
            selected=int(row["selected"]),
            rejected=int(row["rejected"]),
        )
        for row in company_rows
    ]

    role_rows = AnalyticsRepository.get_role_stats(
        db,
        user.id,
        start_date=start_date,
        end_date=end_date,
    )
    role_stats = [
        RoleStatItem(
            role_title=str(row["role_title"]),
            total_applications=int(row["total_applications"]),
            interviews_reached=int(row["interviews_reached"]),
            selected=int(row["selected"]),
        )
        for row in role_rows
    ]

    follow_up_rows = AnalyticsRepository.get_follow_ups_due_items(
        db,
        user.id,
        today=ref_today,
        start_date=start_date,
        end_date=end_date,
    )
    follow_ups_due_items = [FollowUpDueItem(**row) for row in follow_up_rows]

    return DashboardAnalyticsResponse(
        start_date=start_date,
        end_date=end_date,
        stats=stats,
        weekly_activity=weekly_activity,
        monthly_activity=monthly_activity,
        status_distribution=status_distribution,
        interview_conversion_trend=conversion_trend,
        company_stats=company_stats,
        role_stats=role_stats,
        follow_ups_due_items=follow_ups_due_items,
    )

