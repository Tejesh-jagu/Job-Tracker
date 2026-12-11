"""Integration tests for user-scoped companies, job applications, history, duplicates, and isolation."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.db.session import get_db
from app.main import create_app
from app.models.application import ApplicationStatus, JobType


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


def test_company_crud_and_duplicate_name_prevention(auth_client: TestClient) -> None:
    """User can create, list, edit, and delete company records with duplicate-name check."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Ada Lovelace",
        email="ada@example.com",
    )

    create_resp = auth_client.post(
        "/api/v1/companies",
        headers=headers,
        json={
            "name": "Acme Corp",
            "website_url": "https://acme.example.com",
            "careers_url": "https://acme.example.com/careers",
            "location": "San Francisco, CA",
            "industry": "Developer Tools",
            "notes": "Strong engineering culture",
        },
    )
    assert create_resp.status_code == 201
    company = create_resp.json()
    company_id = company["id"]
    assert company["name"] == "Acme Corp"
    assert company["careers_url"] == "https://acme.example.com/careers"

    dup_resp = auth_client.post(
        "/api/v1/companies",
        headers=headers,
        json={"name": "  acme   corp "},
    )
    assert dup_resp.status_code == 409

    list_resp = auth_client.get("/api/v1/companies?q=acme")
    assert list_resp.status_code == 200
    assert len(list_resp.json()) == 1

    patch_resp = auth_client.patch(
        f"/api/v1/companies/{company_id}",
        headers=headers,
        json={"location": "Remote", "careers_url": "https://jobs.acme.example.com"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["location"] == "Remote"
    assert patch_resp.json()["careers_url"] == "https://jobs.acme.example.com"

    del_resp = auth_client.delete(f"/api/v1/companies/{company_id}", headers=headers)
    assert del_resp.status_code == 204

    get_deleted = auth_client.get(f"/api/v1/companies/{company_id}")
    assert get_deleted.status_code == 404


def test_application_crud_and_status_history_lifecycle(auth_client: TestClient) -> None:
    """Creating and updating an application tracks all fields and maintains status history."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Grace Hopper",
        email="grace@example.com",
    )

    create_resp = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Linear Labs",
            "company_careers_url": "https://linear.example.com/careers",
            "job_title": "Senior Backend Engineer",
            "status": ApplicationStatus.APPLIED.value,
            "job_type": JobType.FULL_TIME.value,
            "work_mode": "Remote",
            "location": "United States",
            "salary_min": 160000,
            "salary_max": 190000,
            "currency": "usd",
            "job_url": "https://linear.example.com/jobs/backend",
            "resume_version": "resume-backend-v3.pdf",
            "applied_at": "2026-12-01",
            "notes": "Referred by former teammate.",
            "status_note": "Submitted via careers portal",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    app_id = created["id"]
    assert created["company"]["name"] == "Linear Labs"
    assert created["career_url"] == "https://linear.example.com/careers"
    assert created["job_url"] == "https://linear.example.com/jobs/backend"
    assert created["resume_version"] == "resume-backend-v3.pdf"
    assert created["currency"] == "USD"
    assert created["potential_duplicates"] == []

    # Advance through statuses and verify status history grows automatically
    for next_status, note in [
        (ApplicationStatus.UNDER_REVIEW.value, "Recruiter acknowledged receipt"),
        (ApplicationStatus.INTERVIEW.value, "Scheduled technical round"),
        (ApplicationStatus.SELECTED.value, "Verbal offer received"),
    ]:
        patch_resp = auth_client.patch(
            f"/api/v1/applications/{app_id}",
            headers=headers,
            json={"status": next_status, "status_note": note},
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json()["status"] == next_status

    detail_resp = auth_client.get(f"/api/v1/applications/{app_id}")
    assert detail_resp.status_code == 200
    detail = detail_resp.json()
    assert detail["notes"] == "Referred by former teammate."
    history = detail["status_history"]
    assert len(history) == 4
    assert [entry["to_status"] for entry in history] == [
        "Selected",
        "Interview",
        "Under Review",
        "Applied",
    ]
    assert history[0]["from_status"] == "Interview"
    assert history[0]["note"] == "Scheduled technical round" or history[0]["note"] == "Verbal offer received"
    assert history[0]["note"] == "Verbal offer received"
    assert history[-1]["from_status"] is None

    # Update notes without changing status should NOT create duplicate history entry
    notes_patch = auth_client.patch(
        f"/api/v1/applications/{app_id}",
        headers=headers,
        json={"notes": "Updated compensation notes", "resume_version": "resume-backend-v4.pdf"},
    )
    assert notes_patch.status_code == 200
    assert len(notes_patch.json()["status_history"]) == 4
    assert notes_patch.json()["resume_version"] == "resume-backend-v4.pdf"

    del_resp = auth_client.delete(f"/api/v1/applications/{app_id}", headers=headers)
    assert del_resp.status_code == 204
    assert auth_client.get(f"/api/v1/applications/{app_id}").status_code == 404


def test_search_filter_sort_and_duplicate_detection(auth_client: TestClient) -> None:
    """Search, status/date/job_type filtering, applied date sorting, and duplicate detection work."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Alan Turing",
        email="alan@example.com",
    )

    items = [
        {
            "company_name": "Stripe",
            "job_title": "Platform Engineer",
            "status": "Interview",
            "job_type": "Full-time",
            "applied_at": "2026-12-05",
            "job_url": "https://stripe.com/jobs/1",
        },
        {
            "company_name": "Vercel",
            "job_title": "Solutions Intern",
            "status": "Applied",
            "job_type": "Internship",
            "applied_at": "2026-12-01",
            "job_url": "https://vercel.com/jobs/2",
        },
        {
            "company_name": "Figma",
            "job_title": "Design Systems Contractor",
            "status": "Shortlisted",
            "job_type": "Contract",
            "applied_at": "2026-12-09",
            "job_url": "https://figma.com/jobs/3",
        },
    ]
    for item in items:
        res = auth_client.post("/api/v1/applications", headers=headers, json=item)
        assert res.status_code == 201

    # Default sort is applied_desc
    all_desc = auth_client.get("/api/v1/applications").json()
    assert [a["company"]["name"] for a in all_desc["items"]] == ["Figma", "Stripe", "Vercel"]

    # Sort ascending by applied date
    all_asc = auth_client.get("/api/v1/applications?sort=applied_asc").json()
    assert [a["company"]["name"] for a in all_asc["items"]] == ["Vercel", "Stripe", "Figma"]

    # Search by company or job title
    by_company = auth_client.get("/api/v1/applications?q=stripe").json()
    assert by_company["total"] == 1
    assert by_company["items"][0]["job_title"] == "Platform Engineer"

    by_title = auth_client.get("/api/v1/applications?q=Systems").json()
    assert by_title["total"] == 1
    assert by_title["items"][0]["company"]["name"] == "Figma"

    # Filter by status, job_type, and date range
    by_status = auth_client.get("/api/v1/applications?status=Interview").json()
    assert by_status["total"] == 1

    by_job_type = auth_client.get("/api/v1/applications?job_type=Internship").json()
    assert by_job_type["total"] == 1
    assert by_job_type["items"][0]["company"]["name"] == "Vercel"

    by_date = auth_client.get(
        "/api/v1/applications?applied_from=2026-12-03&applied_to=2026-12-06"
    ).json()
    assert by_date["total"] == 1
    assert by_date["items"][0]["company"]["name"] == "Stripe"

    # Duplicate check by company+title (case-insensitive)
    dup_title = auth_client.get(
        "/api/v1/applications/duplicates",
        params={"company_name": "STRIPE", "job_title": "platform engineer"},
    )
    assert dup_title.status_code == 200
    assert dup_title.json()["has_duplicates"] is True
    assert len(dup_title.json()["matches"]) == 1

    # Duplicate check by job_url
    dup_url = auth_client.get(
        "/api/v1/applications/duplicates",
        params={"job_url": "https://vercel.com/jobs/2"},
    )
    assert dup_url.status_code == 200
    assert dup_url.json()["has_duplicates"] is True
    assert dup_url.json()["matches"][0]["company_name"] == "Vercel"

    # Creating a duplicate surfaces potential_duplicates on the response
    dup_create = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Stripe",
            "job_title": "Platform Engineer",
            "status": "Applied",
            "job_type": "Full-time",
        },
    )
    assert dup_create.status_code == 201
    assert len(dup_create.json()["potential_duplicates"]) == 1


def test_validation_and_user_id_injection_rejected(auth_client: TestClient) -> None:
    """Invalid salary ranges, URLs, and injected user_id fields are rejected."""
    headers = _register_and_get_csrf(
        auth_client,
        full_name="Validation User",
        email="validate@example.com",
    )

    bad_salary = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "BadSalary Inc",
            "job_title": "Engineer",
            "salary_min": 200000,
            "salary_max": 100000,
        },
    )
    assert bad_salary.status_code == 422

    injected_user = auth_client.post(
        "/api/v1/applications",
        headers=headers,
        json={
            "company_name": "Inject Inc",
            "job_title": "Engineer",
            "user_id": "00000000-0000-0000-0000-000000000000",
        },
    )
    assert injected_user.status_code == 422

    bad_url = auth_client.post(
        "/api/v1/companies",
        headers=headers,
        json={"name": "Bad URL Corp", "careers_url": "javascript:alert(1)"},
    )
    assert bad_url.status_code == 422


def test_user_cannot_view_edit_or_delete_another_users_applications_or_companies(
    db_session_factory: sessionmaker[Session],
) -> None:
    """Strict multi-user isolation across companies, applications, duplicates, and status history."""
    app = create_app()

    def override_get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as client_a, TestClient(app) as client_b:
        # Unauthenticated access must fail
        assert client_a.get("/api/v1/applications").status_code == 401
        assert client_a.get("/api/v1/companies").status_code == 401

        headers_a = _register_and_get_csrf(
            client_a,
            full_name="User Alpha",
            email="alpha@example.com",
        )
        headers_b = _register_and_get_csrf(
            client_b,
            full_name="User Beta",
            email="beta@example.com",
        )

        # User A creates a company and an application
        comp_a = client_a.post(
            "/api/v1/companies",
            headers=headers_a,
            json={"name": "Secret Corp", "careers_url": "https://secret.example.com/careers"},
        )
        assert comp_a.status_code == 201
        company_a_id = comp_a.json()["id"]

        app_a = client_a.post(
            "/api/v1/applications",
            headers=headers_a,
            json={
                "company_id": company_a_id,
                "job_title": "Staff Security Engineer",
                "status": "Interview",
                "job_url": "https://secret.example.com/jobs/42",
                "notes": "Private salary expectation",
            },
        )
        assert app_a.status_code == 201
        app_a_id = app_a.json()["id"]

        # User B sees empty lists and no duplicates from User A
        assert client_b.get("/api/v1/companies").json() == []
        assert client_b.get("/api/v1/applications").json()["total"] == 0
        dup_b = client_b.get(
            "/api/v1/applications/duplicates",
            params={
                "company_name": "Secret Corp",
                "job_title": "Staff Security Engineer",
                "job_url": "https://secret.example.com/jobs/42",
            },
        )
        assert dup_b.status_code == 200
        assert dup_b.json()["has_duplicates"] is False

        # User B cannot view, edit, or delete User A's application
        assert client_b.get(f"/api/v1/applications/{app_a_id}").status_code == 404
        assert (
            client_b.patch(
                f"/api/v1/applications/{app_a_id}",
                headers=headers_b,
                json={"status": "Rejected"},
            ).status_code
            == 404
        )
        assert (
            client_b.delete(
                f"/api/v1/applications/{app_a_id}",
                headers=headers_b,
            ).status_code
            == 404
        )

        # User B cannot view, edit, delete, or attach an application to User A's company
        assert client_b.get(f"/api/v1/companies/{company_a_id}").status_code == 404
        assert (
            client_b.patch(
                f"/api/v1/companies/{company_a_id}",
                headers=headers_b,
                json={"name": "Hijacked"},
            ).status_code
            == 404
        )
        assert (
            client_b.delete(
                f"/api/v1/companies/{company_a_id}",
                headers=headers_b,
            ).status_code
            == 404
        )
        assert (
            client_b.post(
                "/api/v1/applications",
                headers=headers_b,
                json={
                    "company_id": company_a_id,
                    "job_title": "Unauthorized Link",
                },
            ).status_code
            == 404
        )

        # Confirm User A's record is completely untouched
        still_intact = client_a.get(f"/api/v1/applications/{app_a_id}")
        assert still_intact.status_code == 200
        assert still_intact.json()["status"] == "Interview"
        assert still_intact.json()["notes"] == "Private salary expectation"

    app.dependency_overrides.clear()

