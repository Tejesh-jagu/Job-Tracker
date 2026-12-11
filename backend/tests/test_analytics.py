"""Integration tests verifying dashboard analytics SQL aggregations against real DB records."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import get_db
from app.main import create_app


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


def test_dashboard_analytics_empty_state(auth_client: TestClient) -> None:
    """New user with no applications receives zeroed KPIs and empty breakdowns."""
    _register_and_get_csrf(
        auth_client,
        full_name="Empty User",
        email="empty@example.com",
    )

    resp = auth_client.get("/api/v1/analytics/dashboard")
    assert resp.status_code == 200
    data = resp.json()

    assert data["stats"] == {
        "total_applications": 0,
        "applications_this_month": 0,
        "under_review": 0,
        "interviews": 0,
        "selected": 0,
        "rejected": 0,
        "follow_ups_due": 0,
        "interview_conversion_rate": 0.0,
    }
    assert len(data["status_distribution"]) == 9
    assert all(item["count"] == 0 for item in data["status_distribution"])
    assert data["company_stats"] == []
    assert data["role_stats"] == []
    assert data["follow_ups_due_items"] == []


def test_dashboard_analytics_calculations_and_date_filters(auth_client: TestClient) -> None:
    """Dashboard KPIs and all 5 chart series match real DB records and date filters."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Analytics User",
        email="analytics@example.com",
    )

    today = date.today()
    this_month_day_1 = today.replace(day=1)
    # Pick a date strictly in a previous month
    prev_month_date = this_month_day_1 - timedelta(days=15)
    yesterday = today - timedelta(days=1)
    next_week = today + timedelta(days=7)

    # 1. Under Review this month, overdue follow-up -> counts as follow_up_due
    r1 = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Stripe",
            "job_title": "Backend Engineer",
            "status": "Under Review",
            "applied_at": this_month_day_1.isoformat(),
            "follow_up_at": yesterday.isoformat(),
        },
    )
    assert r1.status_code == 201

    # 2. Interview this month, follow-up due today -> counts as follow_up_due & converted
    r2 = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Stripe",
            "job_title": "backend engineer",
            "status": "Interview",
            "applied_at": today.isoformat(),
            "follow_up_at": today.isoformat(),
        },
    )
    assert r2.status_code == 201

    # 3. Selected this month, future follow-up -> NOT due, counts as selected & converted
    r3 = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Linear",
            "job_title": "Platform Engineer",
            "status": "Selected",
            "applied_at": today.isoformat(),
            "follow_up_at": next_week.isoformat(),
        },
    )
    assert r3.status_code == 201

    # 4. Previous month application: started Interview, then Rejected -> historical conversion!
    # Also has past follow_up_at, but terminal status Rejected must NOT count as follow_ups_due.
    r4 = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Vercel",
            "job_title": "Backend Engineer",
            "status": "Interview",
            "applied_at": prev_month_date.isoformat(),
            "follow_up_at": yesterday.isoformat(),
        },
    )
    assert r4.status_code == 201
    r4_id = r4.json()["id"]
    p4 = auth_client.patch(
        f"/api/v1/applications/{r4_id}",
        headers=headers,
        json={"status": "Rejected", "status_note": "Role closed after final round"},
    )
    assert p4.status_code == 200

    # 5. Previous month application: Applied (not converted)
    r5 = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Figma",
            "job_title": "Frontend Engineer",
            "status": "Applied",
            "applied_at": prev_month_date.isoformat(),
        },
    )
    assert r5.status_code == 201

    # Full unfiltered dashboard
    resp = auth_client.get("/api/v1/analytics/dashboard")
    assert resp.status_code == 200
    data = resp.json()

    # 3 of 5 reached Interview/Selected (#2 Interview, #3 Selected, #4 historical Interview) => 60.0%
    assert data["stats"] == {
        "total_applications": 5,
        "applications_this_month": 3,
        "under_review": 1,
        "interviews": 1,
        "selected": 1,
        "rejected": 1,
        "follow_ups_due": 2,
        "interview_conversion_rate": 60.0,
    }

    # Weekly & monthly activity totals match the 5 records
    assert sum(pt["count"] for pt in data["monthly_activity"]) == 5

    # Status distribution matches counts
    status_map = {item["status"]: item["count"] for item in data["status_distribution"]}
    assert status_map["Under Review"] == 1
    assert status_map["Interview"] == 1
    assert status_map["Selected"] == 1
    assert status_map["Rejected"] == 1
    assert status_map["Applied"] == 1

    # Company-wise stats: Stripe has 2 (1 interview), Linear 1 (1 selected), Vercel 1 (1 rejected), Figma 1
    companies = {item["company_name"]: item for item in data["company_stats"]}
    assert companies["Stripe"]["total_applications"] == 2
    assert companies["Stripe"]["interviews"] == 1
    assert companies["Linear"]["selected"] == 1
    assert companies["Vercel"]["rejected"] == 1

    # Role-wise stats: "Backend Engineer" / "backend engineer" grouped together => 3 applications, 2 converted
    roles = {item["role_title"].lower(): item for item in data["role_stats"]}
    assert roles["backend engineer"]["total_applications"] == 3
    assert roles["backend engineer"]["interviews_reached"] == 2
    assert roles["platform engineer"]["selected"] == 1

    # Follow-ups due items ordered soonest first (yesterday before today)
    assert len(data["follow_ups_due_items"]) == 2
    assert data["follow_ups_due_items"][0]["follow_up_at"] == yesterday.isoformat()
    assert data["follow_ups_due_items"][1]["follow_up_at"] == today.isoformat()

    # Date filter: restrict strictly to current month => 3 applications (#1, #2, #3), 2 converted => 66.7%
    filtered = auth_client.get(
        "/api/v1/analytics/dashboard",
        params={
            "start_date": this_month_day_1.isoformat(),
            "end_date": today.isoformat(),
        },
    )
    assert filtered.status_code == 200
    f_data = filtered.json()
    assert f_data["stats"]["total_applications"] == 3
    assert f_data["stats"]["applications_this_month"] == 3
    assert f_data["stats"]["rejected"] == 0
    assert f_data["stats"]["interview_conversion_rate"] == 66.7
    assert sum(pt["count"] for pt in f_data["monthly_activity"]) == 3

    # Invalid date range rejected with 422
    invalid_range = auth_client.get(
        "/api/v1/analytics/dashboard",
        params={"start_date": "2026-12-10", "end_date": "2026-12-01"},
    )
    assert invalid_range.status_code == 422


def test_dashboard_analytics_multi_user_isolation(
    db_session_factory: sessionmaker[Session],
) -> None:
    """Analytics endpoint requires auth and only aggregates the logged-in user's records."""
    app = create_app()

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client_a, TestClient(app) as client_b:
        assert client_a.get("/api/v1/analytics/dashboard").status_code == 401

        headers_a = _register_and_get_csrf(
            client_a,
            full_name="User A",
            email="usera@example.com",
        )
        _register_and_get_csrf(
            client_b,
            full_name="User B",
            email="userb@example.com",
        )

        client_a.post(
            "/api/v1/applications",
            headers=headers_a,
            json={
                "company_name": "Alpha Corp",
                "job_title": "Engineer",
                "status": "Interview",
            },
        )

        analytics_a = client_a.get("/api/v1/analytics/dashboard").json()
        analytics_b = client_b.get("/api/v1/analytics/dashboard").json()

        assert analytics_a["stats"]["total_applications"] == 1
        assert analytics_b["stats"]["total_applications"] == 0
        assert analytics_b["company_stats"] == []

    app.dependency_overrides.clear()

