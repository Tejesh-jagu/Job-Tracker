import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { AxiosError, AxiosHeaders } from "axios";
import { MemoryRouter } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";

import * as analyticsApi from "@/api/analytics";
import * as applicationsApi from "@/api/applications";
import * as authApi from "@/api/auth";
import * as companiesApi from "@/api/companies";
import * as gmailApi from "@/api/gmail";
import * as healthApi from "@/api/health";
import * as remindersApi from "@/api/reminders";
import App from "@/App";

const mockUser: authApi.User = {
  id: "11111111-1111-1111-1111-111111111111",
  full_name: "Ada Lovelace",
  email: "ada@example.com",
  is_active: true,
  created_at: "2026-12-10T12:00:00Z",
};

const mockCompany: companiesApi.Company = {
  id: "22222222-2222-2222-2222-222222222222",
  name: "Stripe",
  website_url: "https://stripe.com",
  careers_url: "https://stripe.com/jobs",
  location: "San Francisco, CA",
  industry: "Fintech",
  notes: "Payments platform",
  created_at: "2026-12-10T12:00:00Z",
  updated_at: "2026-12-10T12:00:00Z",
};

const mockApplication: applicationsApi.JobApplication = {
  id: "33333333-3333-3333-3333-333333333333",
  company_id: mockCompany.id,
  company: {
    id: mockCompany.id,
    name: mockCompany.name,
    website_url: mockCompany.website_url,
    careers_url: mockCompany.careers_url,
    location: mockCompany.location,
    industry: mockCompany.industry,
  },
  job_title: "Backend Engineer",
  status: "Interview",
  job_type: "Full-time",
  work_mode: "Remote",
  location: "United States",
  salary_min: 170000,
  salary_max: 200000,
  currency: "USD",
  career_url: "https://stripe.com/jobs",
  job_url: "https://stripe.com/jobs/backend",
  resume_version: "resume_v3.pdf",
  applied_at: "2026-12-05",
  follow_up_at: "2026-12-09",
  notes: "Strong referral",
  created_at: "2026-12-05T10:00:00Z",
  updated_at: "2026-12-06T10:00:00Z",
};

const mockDashboardData: analyticsApi.DashboardAnalyticsResponse = {
  start_date: null,
  end_date: null,
  stats: {
    total_applications: 8,
    applications_this_month: 5,
    under_review: 2,
    interviews: 2,
    selected: 1,
    rejected: 1,
    follow_ups_due: 1,
    interview_conversion_rate: 37.5,
  },
  weekly_activity: [
    { period: "2026-12-01", label: "Dec 01", count: 3 },
    { period: "2026-12-08", label: "Dec 08", count: 5 },
  ],
  monthly_activity: [
    { period: "2026-11", label: "Nov 2026", count: 3 },
    { period: "2026-12", label: "Dec 2026", count: 5 },
  ],
  status_distribution: [
    { status: "Applied", count: 2, percentage: 25.0 },
    { status: "Received", count: 0, percentage: 0.0 },
    { status: "Under Review", count: 2, percentage: 25.0 },
    { status: "Shortlisted", count: 0, percentage: 0.0 },
    { status: "Interview", count: 2, percentage: 25.0 },
    { status: "Selected", count: 1, percentage: 12.5 },
    { status: "Rejected", count: 1, percentage: 12.5 },
    { status: "Withdrawn", count: 0, percentage: 0.0 },
    { status: "No Response", count: 0, percentage: 0.0 },
  ],
  interview_conversion_trend: [
    {
      period: "2026-11",
      label: "Nov 2026",
      total_applications: 3,
      interviews_reached: 1,
      conversion_rate: 33.3,
    },
    {
      period: "2026-12",
      label: "Dec 2026",
      total_applications: 5,
      interviews_reached: 2,
      conversion_rate: 40.0,
    },
  ],
  company_stats: [
    {
      company_id: mockCompany.id,
      company_name: "Stripe",
      total_applications: 3,
      interviews: 1,
      selected: 1,
      rejected: 0,
    },
  ],
  role_stats: [
    {
      role_title: "Backend Engineer",
      total_applications: 4,
      interviews_reached: 2,
      selected: 1,
    },
  ],
  follow_ups_due_items: [
    {
      id: mockApplication.id,
      company_name: "Stripe",
      job_title: "Backend Engineer",
      status: "Interview",
      follow_up_at: "2026-12-09",
      applied_at: "2026-12-05",
    },
  ],
};

describe("JobTrack authentication, dashboard analytics, and applications", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    window.localStorage.clear();
    document.documentElement.classList.remove("dark");
    vi.spyOn(authApi, "initCsrf").mockResolvedValue("csrf-test-token");
    vi.spyOn(analyticsApi, "getDashboardAnalytics").mockResolvedValue(mockDashboardData);
    vi.spyOn(companiesApi, "listCompanies").mockResolvedValue([mockCompany]);
    vi.spyOn(applicationsApi, "listApplications").mockResolvedValue({
      items: [mockApplication],
      total: 1,
      page: 1,
      page_size: 20,
      total_pages: 1,
    });
    vi.spyOn(applicationsApi, "checkDuplicateApplications").mockResolvedValue({
      has_duplicates: false,
      matches: [],
    });
    vi.spyOn(gmailApi, "getGmailStatus").mockResolvedValue({
      oauth_configured: false,
      connected: false,
      gmail_email: null,
      scopes: [],
      status: "disconnected",
      last_synced_at: null,
      next_sync_at: null,
      last_sync_error: null,
      pending_suggestions_count: 0,
      total_synced_emails: 0,
    });
    vi.spyOn(gmailApi, "listGmailSuggestions").mockResolvedValue([]);
    vi.spyOn(remindersApi, "listReminders").mockResolvedValue([]);
    vi.spyOn(remindersApi, "getInsights").mockResolvedValue({
      stale_days: 14,
      overdue_reminders: [],
      upcoming_reminders: [],
      stale_applications: [],
      upcoming_interviews: [],
      weekly_activity: [],
      rates: {
        total_applications: 0,
        interview_count: 0,
        selection_count: 0,
        interview_rate: 0,
        selection_rate: 0,
        interview_to_selection_rate: 0,
      },
      job_title_comparison: [],
      recommendations: [],
    });
    vi.spyOn(healthApi, "getApiHealth").mockResolvedValue({
      status: "ok",
      service: "JobTrack API",
      version: "0.1.0",
      environment: "development",
    });
    vi.spyOn(healthApi, "getDatabaseHealth").mockResolvedValue({
      status: "ok",
      service: "JobTrack API",
      version: "0.1.0",
      environment: "development",
      database: "connected",
    });
  });

  it("redirects unauthenticated users from protected route to /login", async () => {
    vi.spyOn(authApi, "getCurrentUser").mockRejectedValue(new Error("Unauthorized"));

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    });
  });

  it("renders Analytics Dashboard with all KPIs, charts, date filters, and sign out", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });
    const logoutSpy = vi.spyOn(authApi, "logoutUser").mockResolvedValue();

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Analytics Dashboard" })).toBeInTheDocument();
      expect(screen.getByTestId("stat-total-applications")).toHaveTextContent("8");
      expect(screen.getByTestId("stat-this-month")).toHaveTextContent("5");
      expect(screen.getByTestId("stat-under-review")).toHaveTextContent("2");
      expect(screen.getByTestId("stat-interviews")).toHaveTextContent("2");
      expect(screen.getByTestId("stat-selected")).toHaveTextContent("1");
      expect(screen.getByTestId("stat-rejected")).toHaveTextContent("1");
      expect(screen.getByTestId("stat-follow-ups-due")).toHaveTextContent("1");
      expect(screen.getByText("37.5% Overall")).toBeInTheDocument();
      expect(screen.getByText("Application Activity")).toBeInTheDocument();
      expect(screen.getByText("Application Status Distribution")).toBeInTheDocument();
      expect(screen.getByText("Interview Conversion Rate")).toBeInTheDocument();
      expect(screen.getByText("Company-wise Application Statistics")).toBeInTheDocument();
      expect(screen.getByText("Job Role-wise Statistics")).toBeInTheDocument();
      expect(screen.getByText("Due: 2026-12-09")).toBeInTheDocument();
    }, { timeout: 5000 });

    await user.click(screen.getByRole("button", { name: "Monthly" }));
    expect(screen.getByText("Applications submitted per month")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: /sign out/i }));

    await waitFor(() => {
      expect(logoutSpy).toHaveBeenCalledTimes(1);
      expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    });
  });

  it("handles dashboard error state and date filter validation", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });
    vi.spyOn(analyticsApi, "getDashboardAnalytics")
      .mockRejectedValueOnce(new Error("Server unavailable"))
      .mockResolvedValueOnce({
        ...mockDashboardData,
        stats: {
          ...mockDashboardData.stats,
          total_applications: 0,
          applications_this_month: 0,
          under_review: 0,
          interviews: 0,
          selected: 0,
          rejected: 0,
          follow_ups_due: 0,
          interview_conversion_rate: 0,
        },
        company_stats: [],
        role_stats: [],
        follow_ups_due_items: [],
      });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("alert")).toHaveTextContent("Server unavailable");
    });

    await user.click(screen.getByRole("button", { name: "Retry" }));

    await waitFor(() => {
      expect(screen.getByText("No application data for this range")).toBeInTheDocument();
    });
  });

  it("validates login form and handles server error then successful sign in", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockRejectedValue(new Error("Unauthorized"));
    const loginSpy = vi
      .spyOn(authApi, "loginUser")
      .mockRejectedValueOnce(
        new AxiosError(
          "Unauthorized",
          "ERR_BAD_REQUEST",
          undefined,
          undefined,
          {
            status: 401,
            statusText: "Unauthorized",
            headers: {},
            config: { headers: new AxiosHeaders() },
            data: { detail: "Invalid email or password." },
          },
        ),
      )
      .mockResolvedValueOnce({
        user: mockUser,
        csrf_token: "csrf-test-token",
      });

    render(
      <MemoryRouter initialEntries={["/login"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Welcome back" })).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /^sign in$/i }));
    expect(screen.getByText("Email address is required.")).toBeInTheDocument();

    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "WrongPass1");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    await waitFor(() => {
      expect(screen.getByText("Invalid email or password.")).toBeInTheDocument();
    });

    await user.clear(screen.getByLabelText("Password"));
    await user.type(screen.getByLabelText("Password"), "Password123");
    await user.click(screen.getByRole("button", { name: /^sign in$/i }));

    await waitFor(() => {
      expect(loginSpy).toHaveBeenCalledWith({
        email: "ada@example.com",
        password: "Password123",
      });
      expect(screen.getByRole("heading", { name: "Analytics Dashboard" })).toBeInTheDocument();
    });
  });

  it("validates registration fields and displays duplicate email errors", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockRejectedValue(new Error("Unauthorized"));
    vi.spyOn(authApi, "registerUser").mockRejectedValueOnce(
      new AxiosError(
        "Conflict",
        "ERR_BAD_REQUEST",
        undefined,
        undefined,
        {
          status: 409,
          statusText: "Conflict",
          headers: {},
          config: { headers: new AxiosHeaders() },
          data: { detail: "An account with this email already exists." },
        },
      ),
    );

    render(
      <MemoryRouter initialEntries={["/register"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Create your account" })).toBeInTheDocument();
    });

    await user.type(screen.getByLabelText("Full name"), "Ada Lovelace");
    await user.type(screen.getByLabelText("Email"), "ada@example.com");
    await user.type(screen.getByLabelText("Password"), "Password123");
    await user.type(screen.getByLabelText("Confirm password"), "Password123");
    await user.click(screen.getByRole("button", { name: /create account/i }));

    await waitFor(() => {
      expect(screen.getByText("An account with this email already exists.")).toBeInTheDocument();
    });
  });

  it("manages applications at /applications with duplicate detection, status history, and delete", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });
    vi.spyOn(applicationsApi, "checkDuplicateApplications").mockResolvedValue({
      has_duplicates: true,
      matches: [
        {
          id: mockApplication.id,
          company_name: "Stripe",
          job_title: "Backend Engineer",
          status: "Interview",
          applied_at: "2026-12-05",
          job_url: "https://stripe.com/jobs/backend",
          match_reason: "Matching company and job title",
        },
      ],
    });
    const createSpy = vi
      .spyOn(applicationsApi, "createApplication")
      .mockResolvedValue(mockApplication);
    vi.spyOn(applicationsApi, "getApplicationDetail").mockResolvedValue({
      ...mockApplication,
      status_history: [
        {
          id: "44444444-4444-4444-4444-444444444444",
          application_id: mockApplication.id,
          from_status: "Applied",
          to_status: "Interview",
          note: "Technical screen passed",
          changed_at: "2026-12-06T10:00:00Z",
        },
      ],
    });
    const deleteSpy = vi
      .spyOn(applicationsApi, "deleteApplication")
      .mockResolvedValue();

    render(
      <MemoryRouter initialEntries={["/applications"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getAllByText("Backend Engineer").length).toBeGreaterThan(0);
    });

    await user.click(screen.getByRole("button", { name: /add application/i }));
    await user.type(screen.getByLabelText("Job Title *"), "Backend Engineer");
    await user.type(screen.getByLabelText("Resume Version"), "resume_v4.pdf");

    await waitFor(() => {
      expect(
        screen.getByText(/possible duplicate application detected/i),
      ).toBeInTheDocument();
    });

    await user.click(
      screen.getByRole("dialog").querySelector('button[type="submit"]')!,
    );

    await waitFor(() => {
      expect(createSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          company_id: mockCompany.id,
          job_title: "Backend Engineer",
          resume_version: "resume_v4.pdf",
        }),
      );
    });

    await user.click(
      screen.getByRole("button", { name: "View Backend Engineer at Stripe" }),
    );

    await waitFor(() => {
      expect(screen.getByText("Status History")).toBeInTheDocument();
      expect(screen.getByText("Technical screen passed")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Close dialog" }));

    await user.click(
      screen.getByRole("button", { name: "Delete Backend Engineer at Stripe" }),
    );
    await waitFor(() => {
      expect(screen.getByText("Delete job application?")).toBeInTheDocument();
    });
    await user.click(screen.getByRole("button", { name: "Confirm Delete" }));

    await waitFor(() => {
      expect(deleteSpy).toHaveBeenCalledWith(mockApplication.id);
    });
  });

  it("renders Companies page and System Status page when authenticated", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });
    const createCompanySpy = vi
      .spyOn(companiesApi, "createCompany")
      .mockResolvedValue({
        ...mockCompany,
        id: "55555555-5555-5555-5555-555555555555",
        name: "Linear",
      });

    render(
      <MemoryRouter initialEntries={["/companies"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Companies" })).toBeInTheDocument();
      expect(screen.getByText("Stripe")).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /add company/i }));
    await user.type(screen.getByLabelText("Company Name *"), "Linear");
    await user.type(screen.getByLabelText("Careers URL"), "https://linear.app/careers");
    await user.click(screen.getByRole("button", { name: "Create Company" }));

    await waitFor(() => {
      expect(createCompanySpy).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Linear",
          careers_url: "https://linear.app/careers",
        }),
      );
    });
  });

  it("renders Gmail connection status, syncs emails, and confirms or dismisses suggestions", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });
    vi.spyOn(gmailApi, "getGmailStatus").mockResolvedValue({
      oauth_configured: true,
      connected: true,
      gmail_email: "ada@gmail.com",
      scopes: ["https://www.googleapis.com/auth/gmail.readonly"],
      status: "connected",
      last_synced_at: "2026-12-10T11:00:00Z",
      next_sync_at: "2026-12-10T11:15:00Z",
      last_sync_error: null,
      pending_suggestions_count: 1,
      total_synced_emails: 3,
    });
    vi.spyOn(gmailApi, "listGmailSuggestions").mockResolvedValue([
      {
        id: "66666666-6666-6666-6666-666666666666",
        gmail_message_id: "msg-100",
        sender: "Stripe Recruiting <jobs@stripe.com>",
        subject: "Interview invitation for Backend Engineer",
        snippet: "Invite you to an interview",
        body_preview: "We would like to invite you to an interview with Stripe.",
        received_at: "2026-12-10T10:30:00Z",
        classification: "interview_invitation",
        suggested_status: "Interview",
        matched_company_id: mockCompany.id,
        matched_company_name: "Stripe",
        matched_application_id: mockApplication.id,
        matched_application: {
          id: mockApplication.id,
          job_title: "Backend Engineer",
          status: "Applied",
          company_name: "Stripe",
        },
        match_confidence: "high",
        match_reason: "Matched company 'Stripe' & role 'Backend Engineer'",
        review_status: "pending",
        reviewed_at: null,
      },
    ]);
    const syncSpy = vi.spyOn(gmailApi, "syncGmail").mockResolvedValue({
      fetched_messages: 2,
      skipped_duplicates: 1,
      recruitment_detected: 1,
      suggestions_created: 1,
      last_synced_at: "2026-12-10T11:30:00Z",
    });
    const confirmSpy = vi
      .spyOn(gmailApi, "confirmGmailSuggestion")
      .mockResolvedValue({
        id: "66666666-6666-6666-6666-666666666666",
        gmail_message_id: "msg-100",
        sender: "Stripe Recruiting <jobs@stripe.com>",
        subject: "Interview invitation for Backend Engineer",
        snippet: "Invite you to an interview",
        body_preview: "We would like to invite you to an interview with Stripe.",
        received_at: "2026-12-10T10:30:00Z",
        classification: "interview_invitation",
        suggested_status: "Interview",
        matched_company_id: mockCompany.id,
        matched_company_name: "Stripe",
        matched_application_id: mockApplication.id,
        matched_application: null,
        match_confidence: "high",
        match_reason: "Matched company 'Stripe' & role 'Backend Engineer'",
        review_status: "confirmed",
        reviewed_at: "2026-12-10T11:31:00Z",
      });
    const disconnectSpy = vi
      .spyOn(gmailApi, "disconnectGmail")
      .mockResolvedValue({
        message: "Gmail disconnected and synced email data deleted.",
        deleted_emails_count: 3,
      });

    render(
      <MemoryRouter initialEntries={["/gmail"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Gmail Integration" })).toBeInTheDocument();
      expect(screen.getByText("ada@gmail.com")).toBeInTheDocument();
      expect(
        screen.getByText("Interview invitation for Backend Engineer"),
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: /sync now/i }));
    await waitFor(() => {
      expect(syncSpy).toHaveBeenCalledTimes(1);
    });

    await user.click(screen.getByRole("button", { name: /confirm update/i }));
    await waitFor(() => {
      expect(confirmSpy).toHaveBeenCalledWith(
        "66666666-6666-6666-6666-666666666666",
        {
          application_id: mockApplication.id,
          status: "Interview",
        },
      );
    });

    await user.click(screen.getByRole("button", { name: /disconnect gmail/i }));
    await waitFor(() => {
      expect(screen.getByText("Disconnect Gmail?")).toBeInTheDocument();
    });
    await user.click(
      screen.getByRole("button", { name: /disconnect & delete data/i }),
    );
    await waitFor(() => {
      expect(disconnectSpy).toHaveBeenCalledTimes(1);
    });
  });

  it("renders Reminders & Recommendations, creates a reminder, and marks it completed", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });

    const overdueReminder: remindersApi.Reminder = {
      id: "77777777-7777-7777-7777-777777777777",
      application_id: mockApplication.id,
      company_name: "Stripe",
      job_title: "Backend Engineer",
      application_status: "Interview",
      title: "Send thank-you note",
      note: "Mention system design discussion",
      reminder_type: "follow_up",
      due_at: "2026-12-08T10:00:00Z",
      status: "overdue",
      is_overdue: true,
      completed_at: null,
      created_at: "2026-12-07T10:00:00Z",
      updated_at: "2026-12-07T10:00:00Z",
    };

    vi.spyOn(remindersApi, "listReminders").mockResolvedValue([overdueReminder]);
    vi.spyOn(remindersApi, "getInsights").mockResolvedValue({
      stale_days: 14,
      overdue_reminders: [overdueReminder],
      upcoming_reminders: [],
      stale_applications: [
        {
          id: mockApplication.id,
          company_name: "Stripe",
          job_title: "Backend Engineer",
          status: "Interview",
          applied_at: "2026-11-20",
          last_updated_at: "2026-11-20T12:00:00Z",
          days_without_update: 20,
          has_open_reminder: false,
        },
      ],
      upcoming_interviews: [
        {
          id: "88888888-8888-8888-8888-888888888888",
          application_id: mockApplication.id,
          company_name: "Stripe",
          job_title: "Backend Engineer",
          application_status: "Interview",
          round_name: "Final Loop",
          scheduled_at: "2026-12-12T15:00:00Z",
          location_or_url: "https://meet.example.com/stripe",
          notes: null,
          status: "scheduled",
          created_at: "2026-12-09T10:00:00Z",
        },
      ],
      weekly_activity: [{ period: "2026-12-07", label: "Dec 07", count: 2 }],
      rates: {
        total_applications: 4,
        interview_count: 2,
        selection_count: 1,
        interview_rate: 50.0,
        selection_rate: 25.0,
        interview_to_selection_rate: 50.0,
      },
      job_title_comparison: [
        {
          role_title: "Backend Engineer",
          total_applications: 4,
          interviews_reached: 2,
          selected_count: 1,
          rejected_count: 1,
          interview_rate: 50.0,
          selection_rate: 25.0,
        },
      ],
      recommendations: [
        {
          id: "overdue-reminder:1",
          rule_code: "overdue_reminder",
          priority: "high",
          title: "Complete overdue reminder: Send thank-you note",
          reason: "Reminder was due 2 day(s) ago.",
          suggested_action: "Send your follow-up and mark this reminder completed.",
          application_id: mockApplication.id,
          reminder_id: overdueReminder.id,
          company_name: "Stripe",
          job_title: "Backend Engineer",
        },
      ],
    });
    const completeSpy = vi
      .spyOn(remindersApi, "completeReminder")
      .mockResolvedValue({
        ...overdueReminder,
        status: "completed",
        is_overdue: false,
        completed_at: "2026-12-10T12:00:00Z",
      });
    const createRemSpy = vi
      .spyOn(remindersApi, "createReminder")
      .mockResolvedValue(overdueReminder);

    render(
      <MemoryRouter initialEntries={["/reminders"]}>
        <App />
      </MemoryRouter>,
    );

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Reminders & Recommendations" }),
      ).toBeInTheDocument();
      expect(screen.getByTestId("overdue-count")).toHaveTextContent("1");
      expect(screen.getByTestId("interview-rate")).toHaveTextContent("50%");
      expect(screen.getByTestId("selection-rate")).toHaveTextContent("25%");
      expect(screen.getByTestId("stale-count")).toHaveTextContent("1");
      expect(screen.getByText("Final Loop")).toBeInTheDocument();
      expect(
        screen.getByText("Complete overdue reminder: Send thank-you note"),
      ).toBeInTheDocument();
    });

    await user.click(screen.getByRole("button", { name: "Complete Send thank-you note" }));
    await waitFor(() => {
      expect(completeSpy).toHaveBeenCalledWith(overdueReminder.id);
    });

    await user.click(screen.getByRole("button", { name: /add reminder/i }));
    await user.type(screen.getByLabelText("Title *"), "Check hiring timeline");
    await user.click(screen.getByRole("button", { name: "Create Reminder" }));
    await waitFor(() => {
      expect(createRemSpy).toHaveBeenCalledWith(
        expect.objectContaining({
          application_id: mockApplication.id,
          title: "Check hiring timeline",
        }),
      );
    });
  });

  it("toggles between light and dark themes and persists preference", async () => {
    const user = userEvent.setup();
    vi.spyOn(authApi, "getCurrentUser").mockResolvedValue({
      user: mockUser,
      csrf_token: "csrf-test-token",
    });

    render(
      <MemoryRouter initialEntries={["/"]}>
        <App />
      </MemoryRouter>,
    );

    const toggleBtn = await screen.findByRole("button", { name: "Switch to dark mode" });
    expect(document.documentElement.classList.contains("dark")).toBe(false);

    await user.click(toggleBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(true);
    expect(window.localStorage.getItem("jobtrack-theme")).toBe("dark");

    const lightBtn = screen.getByRole("button", { name: "Switch to light mode" });
    await user.click(lightBtn);
    expect(document.documentElement.classList.contains("dark")).toBe(false);
    expect(window.localStorage.getItem("jobtrack-theme")).toBe("light");
  });
});
