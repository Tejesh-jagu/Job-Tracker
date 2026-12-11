"""Services for reminders, upcoming interviews, and rule-based recommendations."""

import uuid
from datetime import UTC, date, datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.application import ApplicationStatus, JobApplication
from app.models.reminder import ApplicationInterview, ApplicationReminder
from app.models.user import User
from app.repositories.analytics import AnalyticsRepository
from app.repositories.application import ApplicationRepository
from app.repositories.reminder import ReminderRepository
from app.schemas.reminder import (
    ActionRecommendation,
    InsightsSummaryResponse,
    InterviewCreate,
    InterviewResponse,
    InterviewStatus,
    InterviewUpdate,
    JobTitleOutcomeItem,
    OutcomeRatesSummary,
    ReminderCreate,
    ReminderResponse,
    ReminderStatus,
    ReminderUpdate,
    StaleApplicationItem,
)
from app.services.analytics import _build_weekly_series


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _serialize_reminder(row: ApplicationReminder, *, now: datetime) -> ReminderResponse:
    due_utc = _ensure_utc(row.due_at)
    is_overdue = row.status != "completed" and due_utc <= now
    effective_status: ReminderStatus = (
        "completed" if row.status == "completed" else ("overdue" if is_overdue else "pending")
    )

    return ReminderResponse(
        id=row.id,
        application_id=row.application_id,
        company_name=row.application.company.name,
        job_title=row.application.job_title,
        application_status=row.application.status,
        title=row.title,
        note=row.note,
        reminder_type=row.reminder_type,
        due_at=due_utc,
        status=effective_status,
        is_overdue=is_overdue,
        completed_at=_ensure_utc(row.completed_at) if row.completed_at else None,
        created_at=_ensure_utc(row.created_at),
        updated_at=_ensure_utc(row.updated_at),
    )


def _serialize_interview(row: ApplicationInterview) -> InterviewResponse:
    return InterviewResponse(
        id=row.id,
        application_id=row.application_id,
        company_name=row.application.company.name,
        job_title=row.application.job_title,
        application_status=row.application.status,
        round_name=row.round_name,
        scheduled_at=_ensure_utc(row.scheduled_at),
        location_or_url=row.location_or_url,
        notes=row.notes,
        status=row.status,  # type: ignore[arg-type]
        created_at=_ensure_utc(row.created_at),
    )


def list_reminders(
    db: Session,
    user: User,
    *,
    filter_mode: str = "all",
    now: datetime | None = None,
) -> list[ReminderResponse]:
    """List reminders owned by user, optionally filtered to overdue, pending, or completed."""
    ref_now = now or _utc_now()
    rows = ReminderRepository.list_reminders(db, user.id)
    serialized = [_serialize_reminder(row, now=ref_now) for row in rows]

    if filter_mode == "overdue":
        return [item for item in serialized if item.is_overdue]
    if filter_mode == "pending":
        return [item for item in serialized if item.status == "pending"]
    if filter_mode == "completed":
        return [item for item in serialized if item.status == "completed"]
    if filter_mode == "open":
        return [item for item in serialized if item.status != "completed"]
    return serialized


def create_reminder(
    db: Session,
    user: User,
    payload: ReminderCreate,
    *,
    now: datetime | None = None,
) -> ReminderResponse:
    """Create a follow-up reminder linked strictly to an application owned by user."""
    application = ApplicationRepository.get_by_id(db, user.id, payload.application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job application not found.",
        )

    ref_now = now or _utc_now()
    due_utc = _ensure_utc(payload.due_at)
    initial_status = "overdue" if due_utc <= ref_now else "pending"

    reminder = ApplicationReminder(
        user_id=user.id,
        application_id=application.id,
        title=payload.title,
        note=payload.note,
        reminder_type=payload.reminder_type,
        due_at=due_utc,
        status=initial_status,
    )
    saved = ReminderRepository.save_reminder(db, reminder)
    reloaded = ReminderRepository.get_reminder_by_id(db, user.id, saved.id)
    assert reloaded is not None
    return _serialize_reminder(reloaded, now=ref_now)


def update_reminder(
    db: Session,
    user: User,
    reminder_id: uuid.UUID,
    payload: ReminderUpdate,
    *,
    now: datetime | None = None,
) -> ReminderResponse:
    """Edit an existing reminder owned by user."""
    reminder = ReminderRepository.get_reminder_by_id(db, user.id, reminder_id)
    if reminder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reminder not found.",
        )

    ref_now = now or _utc_now()
    updates = payload.model_dump(exclude_unset=True)

    if "due_at" in updates and updates["due_at"] is not None:
        reminder.due_at = _ensure_utc(updates.pop("due_at"))
        if reminder.status != "completed" and "status" not in updates:
            reminder.status = "overdue" if reminder.due_at <= ref_now else "pending"

    if "status" in updates and updates["status"] is not None:
        next_status = updates.pop("status")
        reminder.status = next_status
        reminder.completed_at = ref_now if next_status == "completed" else None

    for field, value in updates.items():
        setattr(reminder, field, value)

    saved = ReminderRepository.save_reminder(db, reminder)
    reloaded = ReminderRepository.get_reminder_by_id(db, user.id, saved.id)
    assert reloaded is not None
    return _serialize_reminder(reloaded, now=ref_now)


def complete_reminder(
    db: Session,
    user: User,
    reminder_id: uuid.UUID,
    *,
    now: datetime | None = None,
) -> ReminderResponse:
    """Mark a reminder as completed."""
    return update_reminder(
        db,
        user,
        reminder_id,
        ReminderUpdate(status="completed"),
        now=now,
    )


def delete_reminder(
    db: Session,
    user: User,
    reminder_id: uuid.UUID,
) -> None:
    """Delete a reminder owned by user."""
    reminder = ReminderRepository.get_reminder_by_id(db, user.id, reminder_id)
    if reminder is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reminder not found.",
        )
    ReminderRepository.delete_reminder(db, reminder)


def list_interviews(
    db: Session,
    user: User,
    *,
    upcoming_only: bool = True,
    now: datetime | None = None,
) -> list[InterviewResponse]:
    """List scheduled interviews owned by user."""
    ref_now = now or _utc_now()
    rows = ReminderRepository.list_interviews(
        db,
        user.id,
        upcoming_only=upcoming_only,
        now=ref_now,
    )
    return [_serialize_interview(row) for row in rows]


def create_interview(
    db: Session,
    user: User,
    payload: InterviewCreate,
) -> InterviewResponse:
    """Schedule an interview round for an application owned by user."""
    application = ApplicationRepository.get_by_id(db, user.id, payload.application_id)
    if application is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Job application not found.",
        )

    interview = ApplicationInterview(
        user_id=user.id,
        application_id=application.id,
        round_name=payload.round_name,
        scheduled_at=_ensure_utc(payload.scheduled_at),
        location_or_url=payload.location_or_url,
        notes=payload.notes,
        status="scheduled",
    )
    saved = ReminderRepository.save_interview(db, interview)
    reloaded = ReminderRepository.get_interview_by_id(db, user.id, saved.id)
    assert reloaded is not None
    return _serialize_interview(reloaded)


def update_interview(
    db: Session,
    user: User,
    interview_id: uuid.UUID,
    payload: InterviewUpdate,
) -> InterviewResponse:
    """Update a scheduled interview owned by user."""
    interview = ReminderRepository.get_interview_by_id(db, user.id, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found.",
        )

    updates = payload.model_dump(exclude_unset=True)
    if "scheduled_at" in updates and updates["scheduled_at"] is not None:
        interview.scheduled_at = _ensure_utc(updates.pop("scheduled_at"))
    for field, value in updates.items():
        setattr(interview, field, value)

    saved = ReminderRepository.save_interview(db, interview)
    reloaded = ReminderRepository.get_interview_by_id(db, user.id, saved.id)
    assert reloaded is not None
    return _serialize_interview(reloaded)


def delete_interview(
    db: Session,
    user: User,
    interview_id: uuid.UUID,
) -> None:
    """Delete an interview owned by user."""
    interview = ReminderRepository.get_interview_by_id(db, user.id, interview_id)
    if interview is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Interview not found.",
        )
    ReminderRepository.delete_interview(db, interview)


def _effective_last_update(app: JobApplication) -> datetime:
    """Determine the most recent meaningful update timestamp for staleness checks."""
    applied_dt = datetime.combine(app.applied_at, time(12, 0), tzinfo=UTC)
    if len(app.status_history) > 1:
        latest_history = max(_ensure_utc(h.changed_at) for h in app.status_history)
        return max(latest_history, _ensure_utc(app.updated_at))

    updated_utc = _ensure_utc(app.updated_at)
    created_utc = _ensure_utc(app.created_at)
    if (updated_utc - created_utc).total_seconds() > 60:
        return updated_utc
    return min(applied_dt, created_utc)


def get_insights_and_recommendations(
    db: Session,
    user: User,
    *,
    stale_days: int = 14,
    now: datetime | None = None,
) -> InsightsSummaryResponse:
    """Build reminders, stale apps, interviews, rates, role comparisons, and rule recommendations."""
    ref_now = now or _utc_now()
    ref_today = ref_now.date()

    # 1. Reminders (overdue vs upcoming)
    all_open_reminders = list_reminders(db, user, filter_mode="open", now=ref_now)
    overdue_reminders = [r for r in all_open_reminders if r.is_overdue]
    upcoming_reminders = [r for r in all_open_reminders if not r.is_overdue]
    open_reminder_app_ids = {r.application_id for r in all_open_reminders}

    # 2. Stale applications (active applications without updates for >= stale_days)
    active_apps = ReminderRepository.list_active_applications_with_history(db, user.id)
    stale_apps: list[StaleApplicationItem] = []
    for app in active_apps:
        last_update = _effective_last_update(app)
        days_since = max(0, (ref_now.date() - last_update.date()).days)
        if days_since >= stale_days:
            stale_apps.append(
                StaleApplicationItem(
                    id=app.id,
                    company_name=app.company.name,
                    job_title=app.job_title,
                    status=app.status,
                    applied_at=app.applied_at,
                    last_updated_at=last_update,
                    days_without_update=days_since,
                    has_open_reminder=app.id in open_reminder_app_ids,
                )
            )
    stale_apps.sort(key=lambda item: item.days_without_update, reverse=True)

    # 3. Upcoming interviews
    upcoming_interviews = list_interviews(db, user, upcoming_only=True, now=ref_now)

    # 4. Weekly application activity
    daily_rows = AnalyticsRepository.get_daily_activity_and_conversions(db, user.id)
    weekly_activity = _build_weekly_series(
        daily_rows,
        today=ref_today,
        start_date=None,
        end_date=None,
    )

    # 5. Interview & selection rates
    rate_counts = ReminderRepository.get_outcome_rates(db, user.id)
    total_apps = rate_counts["total_applications"]
    interview_count = rate_counts["interview_count"]
    selection_count = rate_counts["selection_count"]
    rates = OutcomeRatesSummary(
        total_applications=total_apps,
        interview_count=interview_count,
        selection_count=selection_count,
        interview_rate=round((interview_count / total_apps) * 100, 1) if total_apps > 0 else 0.0,
        selection_rate=round((selection_count / total_apps) * 100, 1) if total_apps > 0 else 0.0,
        interview_to_selection_rate=(
            round((selection_count / interview_count) * 100, 1) if interview_count > 0 else 0.0
        ),
    )

    # 6. Job title comparison
    title_rows = ReminderRepository.get_job_title_comparison(db, user.id)
    job_title_comparison: list[JobTitleOutcomeItem] = []
    for row in title_rows:
        row_total = int(row["total_applications"])
        row_interviews = int(row["interviews_reached"])
        row_selected = int(row["selected_count"])
        job_title_comparison.append(
            JobTitleOutcomeItem(
                role_title=str(row["role_title"]),
                total_applications=row_total,
                interviews_reached=row_interviews,
                selected_count=row_selected,
                rejected_count=int(row["rejected_count"]),
                interview_rate=round((row_interviews / row_total) * 100, 1) if row_total > 0 else 0.0,
                selection_rate=round((row_selected / row_total) * 100, 1) if row_total > 0 else 0.0,
            )
        )

    # 7. Understandable rule-based recommendations
    recommendations: list[ActionRecommendation] = []

    for rem in overdue_reminders[:5]:
        days_late = max(0, (ref_now.date() - rem.due_at.date()).days)
        recommendations.append(
            ActionRecommendation(
                id=f"overdue-reminder:{rem.id}",
                rule_code="overdue_reminder",
                priority="high",
                title=f"Complete overdue reminder: {rem.title}",
                reason=(
                    f"Reminder for {rem.job_title} at {rem.company_name} was due on "
                    f"{rem.due_at.date().isoformat()} ({days_late} day(s) ago)."
                ),
                suggested_action="Send your follow-up and mark this reminder completed.",
                application_id=rem.application_id,
                reminder_id=rem.id,
                company_name=rem.company_name,
                job_title=rem.job_title,
            )
        )

    seven_days_out = ref_now + timedelta(days=7)
    for iv in upcoming_interviews:
        if iv.scheduled_at <= seven_days_out:
            recommendations.append(
                ActionRecommendation(
                    id=f"interview-prep:{iv.id}",
                    rule_code="upcoming_interview_prep",
                    priority="high",
                    title=f"Prepare for {iv.round_name} at {iv.company_name}",
                    reason=(
                        f"Your {iv.job_title} interview ({iv.round_name}) is scheduled for "
                        f"{iv.scheduled_at.strftime('%Y-%m-%d %H:%M UTC')}."
                    ),
                    suggested_action="Review job requirements, company notes, and prepare role questions.",
                    application_id=iv.application_id,
                    company_name=iv.company_name,
                    job_title=iv.job_title,
                )
            )

    for stale in stale_apps[:6]:
        if stale.status == ApplicationStatus.INTERVIEW:
            recommendations.append(
                ActionRecommendation(
                    id=f"post-interview:{stale.id}",
                    rule_code="post_interview_follow_up",
                    priority="high",
                    title=f"Follow up on {stale.job_title} interview at {stale.company_name}",
                    reason=(
                        f"Application is in Interview stage with no status update for "
                        f"{stale.days_without_update} days."
                    ),
                    suggested_action="Send a polite post-interview check-in to your recruiter.",
                    application_id=stale.id,
                    company_name=stale.company_name,
                    job_title=stale.job_title,
                )
            )
        elif not stale.has_open_reminder:
            is_very_old = stale.days_without_update >= max(stale_days * 2, 30)
            recommendations.append(
                ActionRecommendation(
                    id=f"stale-app:{stale.id}",
                    rule_code="stale_application",
                    priority="medium" if not is_very_old else "high",
                    title=f"Check in on {stale.job_title} at {stale.company_name}",
                    reason=(
                        f"Status has remained '{stale.status.value}' for {stale.days_without_update} days "
                        f"(threshold: {stale_days} days) with no active reminder."
                    ),
                    suggested_action=(
                        "Send a status check-in or mark as 'No Response' if closed."
                        if is_very_old
                        else "Create a follow-up reminder and reach out to the hiring contact."
                    ),
                    application_id=stale.id,
                    company_name=stale.company_name,
                    job_title=stale.job_title,
                )
            )

    # Job title conversion comparison insight
    if len(job_title_comparison) >= 2:
        low_roles = [
            r for r in job_title_comparison if r.total_applications >= 3 and r.interview_rate == 0.0
        ]
        strong_roles = [r for r in job_title_comparison if r.interview_rate > 0.0]
        if low_roles and strong_roles:
            weakest = low_roles[0]
            strongest = max(strong_roles, key=lambda r: r.interview_rate)
            recommendations.append(
                ActionRecommendation(
                    id=f"role-insight:{weakest.role_title.lower()}",
                    rule_code="job_title_performance",
                    priority="medium",
                    title=f"Refine resume targeting for '{weakest.role_title}'",
                    reason=(
                        f"'{weakest.role_title}' has 0.0% interview conversion across "
                        f"{weakest.total_applications} applications, while '{strongest.role_title}' "
                        f"converts at {strongest.interview_rate}%."
                    ),
                    suggested_action="Tailor resume keywords and highlight measurable results for this role.",
                    job_title=weakest.role_title,
                )
            )

    # Weekly pipeline momentum rule
    if total_apps > 0 and weekly_activity and weekly_activity[-1].count == 0:
        recommendations.append(
            ActionRecommendation(
                id="weekly-momentum:current-week",
                rule_code="weekly_activity",
                priority="low",
                title="Keep weekly application momentum active",
                reason="0 new applications have been logged during the current week.",
                suggested_action="Review saved companies and submit 2–3 targeted applications this week.",
            )
        )

    return InsightsSummaryResponse(
        stale_days=stale_days,
        overdue_reminders=overdue_reminders,
        upcoming_reminders=upcoming_reminders,
        stale_applications=stale_apps,
        upcoming_interviews=upcoming_interviews,
        weekly_activity=weekly_activity,
        rates=rates,
        job_title_comparison=job_title_comparison,
        recommendations=recommendations,
    )

