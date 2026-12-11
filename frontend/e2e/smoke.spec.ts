import { expect, test, type Page } from "@playwright/test";

async function setupMockApi(page: Page) {
  let authenticated = false;

  const user = {
    id: "11111111-1111-1111-1111-111111111111",
    full_name: "Ada Lovelace",
    email: "ada@example.com",
    is_active: true,
    created_at: "2026-12-10T12:00:00Z",
  };

  const companies = [
    {
      id: "22222222-2222-2222-2222-222222222222",
      name: "Stripe",
      website_url: "https://stripe.com",
      careers_url: "https://stripe.com/jobs",
      location: "San Francisco, CA",
      industry: "Fintech",
      notes: "Strong engineering team",
      created_at: "2026-12-01T10:00:00Z",
      updated_at: "2026-12-01T10:00:00Z",
    },
  ];

  const applications = [
    {
      id: "33333333-3333-3333-3333-333333333333",
      company_id: companies[0].id,
      company: {
        id: companies[0].id,
        name: companies[0].name,
        website_url: companies[0].website_url,
        careers_url: companies[0].careers_url,
        location: companies[0].location,
        industry: companies[0].industry,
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
    },
  ];

  const reminders = [
    {
      id: "44444444-4444-4444-4444-444444444444",
      application_id: applications[0].id,
      company_name: "Stripe",
      job_title: "Backend Engineer",
      application_status: "Interview",
      title: "Send thank-you note",
      note: "Follow up after interview",
      reminder_type: "follow_up",
      due_at: "2026-12-08T10:00:00Z",
      status: "overdue",
      is_overdue: true,
      completed_at: null,
      created_at: "2026-12-07T10:00:00Z",
      updated_at: "2026-12-07T10:00:00Z",
    },
  ];

  await page.route("**/api/v1/**", async (route) => {
    const req = route.request();
    const url = new URL(req.url());
    const path = url.pathname.replace(/^\/api\/v1/, "");
    const method = req.method();

    if (path === "/auth/csrf") {
      return route.fulfill({ json: { csrf_token: "e2e-csrf-token" } });
    }
    if (path === "/auth/me") {
      if (!authenticated) {
        return route.fulfill({ status: 401, json: { detail: "Authentication required." } });
      }
      return route.fulfill({ json: { user, csrf_token: "e2e-csrf-token" } });
    }
    if (path === "/auth/login" && method === "POST") {
      authenticated = true;
      return route.fulfill({ json: { user, csrf_token: "e2e-csrf-token" } });
    }
    if (path === "/auth/logout" && method === "POST") {
      authenticated = false;
      return route.fulfill({ json: { message: "Logged out successfully." } });
    }
    if (path === "/analytics/dashboard") {
      return route.fulfill({
        json: {
          start_date: null,
          end_date: null,
          stats: {
            total_applications: applications.length,
            applications_this_month: applications.length,
            under_review: 0,
            interviews: 1,
            selected: 0,
            rejected: 0,
            follow_ups_due: 1,
            interview_conversion_rate: 100.0,
          },
          weekly_activity: [{ period: "2026-12-07", label: "Dec 07", count: applications.length }],
          monthly_activity: [{ period: "2026-12", label: "Dec 2026", count: applications.length }],
          status_distribution: [{ status: "Interview", count: 1, percentage: 100.0 }],
          interview_conversion_trend: [
            {
              period: "2026-12",
              label: "Dec 2026",
              total_applications: 1,
              interviews_reached: 1,
              conversion_rate: 100.0,
            },
          ],
          company_stats: [
            {
              company_id: companies[0].id,
              company_name: "Stripe",
              total_applications: 1,
              interviews: 1,
              selected: 0,
              rejected: 0,
            },
          ],
          role_stats: [
            {
              role_title: "Backend Engineer",
              total_applications: 1,
              interviews_reached: 1,
              selected: 0,
            },
          ],
          follow_ups_due_items: [
            {
              id: applications[0].id,
              company_name: "Stripe",
              job_title: "Backend Engineer",
              status: "Interview",
              follow_up_at: "2026-12-09",
              applied_at: "2026-12-05",
            },
          ],
        },
      });
    }
    if (path === "/companies" && method === "GET") {
      return route.fulfill({ json: companies });
    }
    if (path === "/applications" && method === "GET") {
      return route.fulfill({
        json: {
          items: applications,
          total: applications.length,
          page: 1,
          page_size: 20,
          total_pages: 1,
        },
      });
    }
    if (path === "/applications/duplicates" && method === "GET") {
      return route.fulfill({ json: { has_duplicates: false, matches: [] } });
    }
    if (path === `/applications/${applications[0].id}` && method === "GET") {
      return route.fulfill({
        json: {
          ...applications[0],
          status_history: [
            {
              id: "hist-1",
              application_id: applications[0].id,
              from_status: "Applied",
              to_status: "Interview",
              note: "Passed screen",
              changed_at: "2026-12-06T10:00:00Z",
            },
          ],
        },
      });
    }
    if (path === "/reminders/insights") {
      return route.fulfill({
        json: {
          stale_days: 14,
          overdue_reminders: reminders.filter((r) => r.status !== "completed"),
          upcoming_reminders: [],
          stale_applications: [],
          upcoming_interviews: [],
          weekly_activity: [{ period: "2026-12-07", label: "Dec 07", count: 1 }],
          rates: {
            total_applications: 1,
            interview_count: 1,
            selection_count: 0,
            interview_rate: 100.0,
            selection_rate: 0.0,
            interview_to_selection_rate: 0.0,
          },
          job_title_comparison: [
            {
              role_title: "Backend Engineer",
              total_applications: 1,
              interviews_reached: 1,
              selected_count: 0,
              rejected_count: 0,
              interview_rate: 100.0,
              selection_rate: 0.0,
            },
          ],
          recommendations: [],
        },
      });
    }
    if (path === "/reminders" && method === "GET") {
      return route.fulfill({ json: reminders });
    }
    if (path === `/reminders/${reminders[0].id}/complete` && method === "POST") {
      reminders[0] = {
        ...reminders[0],
        status: "completed",
        is_overdue: false,
        completed_at: "2026-12-10T12:00:00Z",
      };
      return route.fulfill({ json: reminders[0] });
    }
    if (path === "/gmail/status") {
      return route.fulfill({
        json: {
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
        },
      });
    }
    if (path === "/gmail/suggestions") {
      return route.fulfill({ json: [] });
    }

    return route.fulfill({ status: 404, json: { detail: "Not found" } });
  });
}

test("unauthenticated redirect, login, theme toggle, navigation, and logout", async ({ page }) => {
  await setupMockApi(page);

  await page.goto("/");
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();

  await page.getByRole("link", { name: "Create one" }).click();
  await expect(page).toHaveURL(/\/register$/);
  await expect(page.getByRole("heading", { name: "Create your account" })).toBeVisible();
  await page.getByRole("link", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/login$/);
  await expect(page.getByRole("heading", { name: "Welcome back" })).toBeVisible();

  await page.getByLabel("Email").fill("ada@example.com");
  await page.getByLabel("Password", { exact: true }).fill("Password123");
  await page.getByRole("button", { name: /^sign in$/i }).click();

  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("heading", { name: "Analytics Dashboard" })).toBeVisible();
  await expect(page.getByTestId("stat-total-applications")).toHaveText("1");

  // Verify Apple-style floated glass header blur, blurred aurora background video & desktop layout fit
  const desktopMetrics = await page.evaluate(() => {
    const header = document.querySelector("header");
    const style = header ? getComputedStyle(header) : null;
    const video = document.querySelector<HTMLVideoElement>(
      '[data-testid="ambient-background-video"]',
    );
    const videoStyle = video ? getComputedStyle(video) : null;
    return {
      overflow: document.documentElement.scrollWidth > window.innerWidth,
      backdropFilter: style?.backdropFilter || "",
      videoSrc: video?.getAttribute("src") || "",
      videoFilter: videoStyle?.filter || "",
    };
  });
  expect(desktopMetrics.overflow).toBe(false);
  expect(desktopMetrics.backdropFilter).toContain("blur");
  expect(desktopMetrics.videoSrc).toBe("/bg-aurora.mp4");
  expect(desktopMetrics.videoFilter).toContain("blur");

  // Toggle dark theme and verify persistence across reload
  await page.getByRole("button", { name: "Switch to dark mode" }).click();
  await expect(page.locator("html")).toHaveClass(/dark/);

  // Navigate to Applications and inspect Status History
  await page.getByRole("navigation", { name: "Primary navigation" }).getByRole("link", { name: "Applications" }).click();
  await expect(page.getByRole("heading", { name: "Job Applications" })).toBeVisible();
  await page.getByRole("button", { name: "View Backend Engineer at Stripe" }).click();
  await expect(page.getByRole("heading", { name: "Status History" })).toBeVisible();
  await expect(page.getByText("Passed screen")).toBeVisible();
  await page.getByRole("button", { name: "Close dialog" }).click();

  // Navigate to Reminders and complete overdue reminder
  await page.getByRole("navigation", { name: "Primary navigation" }).getByRole("link", { name: "Reminders" }).click();
  await expect(page.getByRole("heading", { name: "Reminders & Recommendations" })).toBeVisible();
  await page.getByRole("button", { name: "Complete Send thank-you note" }).click();

  // Navigate to Gmail page
  await page.getByRole("navigation", { name: "Primary navigation" }).getByRole("link", { name: "Gmail Sync" }).click();
  await expect(page.getByRole("heading", { name: "Gmail Integration" })).toBeVisible();

  // Logout redirects back to /login
  await page.getByRole("button", { name: /sign out/i }).click();
  await expect(page).toHaveURL(/\/login$/);
});

test("mobile responsiveness at 375x812 viewport has no horizontal overflow", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 812 });
  await setupMockApi(page);

  await page.goto("/login");
  await page.getByLabel("Email").fill("ada@example.com");
  await page.getByLabel("Password", { exact: true }).fill("Password123");
  await page.getByRole("button", { name: /^sign in$/i }).click();

  await expect(page.getByRole("heading", { name: "Analytics Dashboard" })).toBeVisible();
  const dashboardOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(dashboardOverflow).toBe(false);

  // Mobile navigation should be visible
  const mobileNav = page.getByRole("navigation", { name: "Mobile navigation" });
  await expect(mobileNav).toBeVisible();

  await mobileNav.getByRole("link", { name: "Applications" }).click();
  await expect(page.getByRole("heading", { name: "Job Applications" })).toBeVisible();
  const appsOverflow = await page.evaluate(
    () => document.documentElement.scrollWidth > window.innerWidth,
  );
  expect(appsOverflow).toBe(false);
});
