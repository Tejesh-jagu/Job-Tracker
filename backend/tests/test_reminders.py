"""Integration tests for reminders, background overdue checks, interviews, and recommendations."""

from datetime import UTC, date, datetime, timedelta
import uuid

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import get_db
from app.main import create_app
from app.models.reminder import ApplicationReminder
from app.repositories.reminder import ReminderRepository


def _register_and_get_csrf(
    client: TestClient,
    *,
    full_name: str,
    email: str,
    password: str = "Password123",
) -> dict[str, str]:
    csrf_resp = client.get("/api/v1/auth/csrf")
    assert csrf_resp.status_code == 200
    pre_csrf = csrf_resp.json()["csrf_token"]

    reg = client.post(
        "/api/v1/auth/register",
        headers={settings.CSRF_HEADER_NAME: pre_csrf},
        json={"full_name": full_name, "email": email, "password": password},
    )
    assert reg.status_code == 201
    return {settings.CSRF_HEADER_NAME: reg.json()["csrf_token"]}


def test_reminder_crud_overdue_background_check_and_completion(
    auth_client: TestClient,
    db_session: Session,
) -> None:
    """Create, edit, filter, mark overdue via background check, and complete reminders."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Reminder User",
        email="rem@example.com",
    )

    app_resp = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Stripe",
            "job_title": "Backend Engineer",
            "status": "Applied",
        },
    )
    assert app_resp.status_code == 201
    app_id = app_resp.json()["id"]

    now = datetime.now(UTC)
    past_due = (now - timedelta(days=2)).isoformat()
    future_due = (now + timedelta(days=3)).isoformat()

    # Create an overdue reminder and a future reminder
    rem_past = auth_client.post(
        "/api/v1/reminders",
        headers=headers,
        json={
            "application_id": app_id,
            "title": "Follow up with recruiter",
            "note": "Send polite check-in email",
            "reminder_type": "follow_up",
            "due_at": past_due,
        },
    )
    assert rem_past.status_code == 201
    past_id = rem_past.json()["id"]
    assert rem_past.json()["is_overdue"] is True
    assert rem_past.json()["status"] == "overdue"

    rem_future = auth_client.post(
        "/api/v1/reminders",
        headers=headers,
        json={
            "application_id": app_id,
            "title": "Second check-in",
            "due_at": future_due,
        },
    )
    assert rem_future.status_code == 201
    future_id = rem_future.json()["id"]
    assert rem_future.json()["status"] == "pending"

    # Simulate a pending reminder becoming due and processed by the background job
    db_row = db_session.scalar(
        select(ApplicationReminder).where(
            ApplicationReminder.id == uuid.UUID(rem_future.json()["id"])
        )
    )
    assert db_row is not None
    # Create an additional DB-level pending past-due reminder to verify scheduled batch update
    pending_past = ApplicationReminder(
        user_id=db_row.user_id,
        application_id=db_row.application_id,
        title="Scheduled job check target",
        reminder_type="check_in",
        due_at=now - timedelta(hours=4),
        status="pending",
    )
    db_session.add(pending_past)
    db_session.commit()

    updated_count = ReminderRepository.mark_overdue_pending_reminders(db_session, now)
    assert updated_count >= 1
    db_session.refresh(pending_past)
    assert pending_past.status == "overdue"
    assert pending_past.last_checked_at is not None

    # Filter overdue reminders
    overdue_list = auth_client.get("/api/v1/reminders?filter=overdue").json()
    assert len(overdue_list) == 2

    # Edit reminder title and reschedule future_id
    edit_resp = auth_client.patch(
        f"/api/v1/reminders/{future_id}",
        headers=headers,
        json={
            "title": "Updated check-in title",
            "note": "Attach updated portfolio",
            "due_at": (now + timedelta(days=5)).isoformat(),
        },
    )
    assert edit_resp.status_code == 200
    assert edit_resp.json()["title"] == "Updated check-in title"
    assert edit_resp.json()["note"] == "Attach updated portfolio"

    # Complete overdue reminder
    complete_resp = auth_client.post(
        f"/api/v1/reminders/{past_id}/complete",
        headers=headers,
    )
    assert complete_resp.status_code == 200
    assert complete_resp.json()["status"] == "completed"
    assert complete_resp.json()["is_overdue"] is False
    assert complete_resp.json()["completed_at"] is not None

    completed_list = auth_client.get("/api/v1/reminders?filter=completed").json()
    assert len(completed_list) == 1
    assert completed_list[0]["id"] == past_id

    # Delete reminder
    del_resp = auth_client.delete(f"/api/v1/reminders/{future_id}", headers=headers)
    assert del_resp.status_code == 204


def test_recommendations_stale_apps_interviews_rates_and_title_comparison(
    auth_client: TestClient,
) -> None:
    """Insights endpoint computes stale apps, interviews, rates, role comparisons, and rules."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Insights User",
        email="insights@example.com",
    )

    today = date.today()
    twenty_days_ago = (today - timedelta(days=20)).isoformat()
    five_days_ago = (today - timedelta(days=5)).isoformat()
    now = datetime.now(UTC)

    # 1. Stale application (20 days ago, still Applied, no open reminder)
    stale_app = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Acme Corp",
            "job_title": "Data Analyst",
            "status": "Applied",
            "applied_at": twenty_days_ago,
        },
    ).json()

    # 2 & 3. Two more Data Analyst applications (total 3 with 0% interview rate -> role tip)
    for comp in ("Beta Corp", "Gamma Corp"):
        r = auth_client.post(
            "/api/v1/applications",
            headers=headers,
            json={
                "company_name": comp,
                "job_title": "Data Analyst",
                "status": "Rejected",
                "applied_at": five_days_ago,
            },
        )
        assert r.status_code == 201

    # 4. Backend Engineer: Interview with upcoming interview in 2 days
    iv_app = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Linear",
            "job_title": "Backend Engineer",
            "status": "Interview",
            "applied_at": five_days_ago,
        },
    ).json()

    # 5. Backend Engineer: Selected
    sel_app = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Vercel",
            "job_title": "Backend Engineer",
            "status": "Selected",
            "applied_at": today.isoformat(),
        },
    ).json()
    assert sel_app["status"] == "Selected"

    # Schedule upcoming interview for Linear
    iv_resp = auth_client.post(
        "/api/v1/reminders/interviews",
        headers=headers,
        json={
            "application_id": iv_app["id"],
            "round_name": "System Design Round",
            "scheduled_at": (now + timedelta(days=2)).isoformat(),
            "location_or_url": "https://meet.example.com/linear",
        },
    )
    assert iv_resp.status_code == 201

    # Create an overdue reminder on stale_app? Wait: keep stale_app without reminder so stale rule fires,
    # and add an overdue reminder on iv_app so overdue_reminder rule also fires!
    rem_resp = auth_client.post(
        "/api/v1/reminders",
        headers=headers,
        json={
            "application_id": iv_app["id"],
            "title": "Confirm interview slot",
            "due_at": (now - timedelta(hours=3)).isoformat(),
        },
    )
    assert rem_resp.status_code == 201

    # Query insights with stale_days=14
    insights = auth_client.get("/api/v1/reminders/insights?stale_days=14").json()

    assert len(insights["overdue_reminders"]) == 1
    assert len(insights["upcoming_interviews"]) == 1
    assert insights["upcoming_interviews"][0]["round_name"] == "System Design Round"

    # Stale applications: Acme Corp Data Analyst (20 days old)
    assert len(insights["stale_applications"]) == 1
    assert insights["stale_applications"][0]["id"] == stale_app["id"]
    assert insights["stale_applications"][0]["days_without_update"] >= 20

    # With configurable stale_days=25, Acme Corp (20 days) is NOT stale
    insights_25 = auth_client.get("/api/v1/reminders/insights?stale_days=25").json()
    assert insights_25["stale_applications"] == []

    # Rates: 5 total, 2 reached Interview/Selected (40.0%), 1 Selected (20.0%), interview->selection 50.0%
    assert insights["rates"] == {
        "total_applications": 5,
        "interview_count": 2,
        "selection_count": 1,
        "interview_rate": 40.0,
        "selection_rate": 20.0,
        "interview_to_selection_rate": 50.0,
    }

    # Weekly activity includes current week
    assert sum(pt["count"] for pt in insights["weekly_activity"]) >= 4

    # Job title comparison
    titles = {row["role_title"]: row for row in insights["job_title_comparison"]}
    assert titles["Data Analyst"]["total_applications"] == 3
    assert titles["Data Analyst"]["interview_rate"] == 0.0
    assert titles["Backend Engineer"]["total_applications"] == 2
    assert titles["Backend Engineer"]["interview_rate"] == 100.0
    assert titles["Backend Engineer"]["selection_rate"] == 50.0

    # Recommendations should include overdue_reminder, upcoming_interview_prep, stale_application, and job_title_performance
    rule_codes = {rec["rule_code"] for rec in insights["recommendations"]}
    assert {
        "overdue_reminder",
        "upcoming_interview_prep",
        "stale_application",
        "job_title_performance",
    }.issubset(rule_codes)


def test_reminders_and_recommendations_multi_user_isolation(
    db_session_factory: sessionmaker[Session],
) -> None:
    """Reminders, interviews, and recommendations belong strictly to the authenticated user."""
    app = create_app()

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client_a, TestClient(app) as client_b:
        assert client_a.get("/api/v1/reminders").status_code == 401
        assert client_a.get("/api/v1/reminders/insights").status_code == 401

        headers_a = _register_and_get_csrf(
            client_a,
            full_name="Owner A",
            email="ownera@example.com",
        )
        headers_b = _register_and_get_csrf(
            client_b,
            full_name="Other B",
            email="otherb@example.com",
        )

        app_a = client_a.post(
            "/api/v1/applications",
            headers=headers_a,
            json={"company_name": "SecretCo", "job_title": "Engineer", "status": "Interview"},
        ).json()

        due = (datetime.now(UTC) + timedelta(days=1)).isoformat()
        rem_a = client_a.post(
            "/api/v1/reminders",
            headers=headers_a,
            json={"application_id": app_a["id"], "title": "Private follow-up", "due_at": due},
        ).json()
        iv_a = client_a.post(
            "/api/v1/reminders/interviews",
            headers=headers_a,
            json={
                "application_id": app_a["id"],
                "round_name": "Final Round",
                "scheduled_at": due,
            },
        ).json()

        # User B sees empty lists and zero insights
        assert client_b.get("/api/v1/reminders").json() == []
        assert client_b.get("/api/v1/reminders/interviews").json() == []
        b_insights = client_b.get("/api/v1/reminders/insights").json()
        assert b_insights["rates"]["total_applications"] == 0
        assert b_insights["recommendations"] == []

        # User B cannot create reminders/interviews for User A's application or touch User A's records
        assert (
            client_b.post(
                "/api/v1/reminders",
                headers=headers_b,
                json={"application_id": app_a["id"], "title": "Hijack", "due_at": due},
            ).status_code
            == 404
        )
        assert (
            client_b.patch(
                f"/api/v1/reminders/{rem_a['id']}",
                headers=headers_b,
                json={"title": "Edited by B"},
            ).status_code
            == 404
        )
        assert (
            client_b.post(
                f"/api/v1/reminders/{rem_a['id']}/complete",
                headers=headers_b,
            ).status_code
            == 404
        )
        assert (
            client_b.delete(
                f"/api/v1/reminders/{rem_a['id']}",
                headers=headers_b,
            ).status_code
            == 404
        )
        assert (
            client_b.delete(
                f"/api/v1/reminders/interviews/{iv_a['id']}",
                headers=headers_b,
            ).status_code
            == 404
        )

    app.dependency_overrides.clear()
