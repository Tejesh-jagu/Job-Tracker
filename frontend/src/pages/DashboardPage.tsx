import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  BellRing,
  CalendarDays,
  CheckCircle2,
  Clock,
  Layers,
  Loader2,
  RefreshCw,
  TrendingUp,
  UserCheck,
  XCircle,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  getDashboardAnalytics,
  type DashboardAnalyticsResponse,
} from "@/api/analytics";
import type { ApplicationStatus } from "@/api/applications";
import { extractApiErrorMessage } from "@/api/client";
import { StatusBadge } from "@/components/applications/StatusBadge";
import { AppShell } from "@/components/layout/AppShell";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";

const STATUS_BAR_COLORS: Record<ApplicationStatus, string> = {
  Applied: "#0284c7",
  Received: "#0891b2",
  "Under Review": "#d97706",
  Shortlisted: "#0d9488",
  Interview: "#0071e3",
  Selected: "#059669",
  Rejected: "#e11d48",
  Withdrawn: "#64748b",
  "No Response": "#71717a",
};

const TOOLTIP_STYLE = {
  backgroundColor: "var(--popover)",
  borderColor: "var(--border)",
  color: "var(--popover-foreground)",
  borderRadius: "12px",
  fontSize: "12px",
};

function toIsoDate(dateValue: Date): string {
  return dateValue.toISOString().slice(0, 10);
}

function getPresetRange(preset: "30d" | "90d" | "month" | "all"): {
  start: string;
  end: string;
} {
  const today = new Date();
  const end = toIsoDate(today);

  if (preset === "all") {
    return { start: "", end: "" };
  }
  if (preset === "month") {
    const first = new Date(today.getFullYear(), today.getMonth(), 1);
    return { start: toIsoDate(first), end };
  }
  const days = preset === "30d" ? 29 : 89;
  const start = new Date(today);
  start.setDate(today.getDate() - days);
  return { start: toIsoDate(start), end };
}

export function DashboardPage() {
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [activityMode, setActivityMode] = useState<"weekly" | "monthly">("weekly");

  const [data, setData] = useState<DashboardAnalyticsResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadAnalytics = useCallback(async () => {
    if (startDate && endDate && endDate < startDate) {
      setError("End date must be on or after start date.");
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const response = await getDashboardAnalytics({
        start_date: startDate || undefined,
        end_date: endDate || undefined,
      });
      setData(response);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load dashboard analytics."));
    } finally {
      setLoading(false);
    }
  }, [startDate, endDate]);

  useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics]);

  const applyPreset = (preset: "30d" | "90d" | "month" | "all") => {
    const range = getPresetRange(preset);
    setStartDate(range.start);
    setEndDate(range.end);
  };

  const stats = data?.stats;
  const activitySeries =
    activityMode === "weekly"
      ? (data?.weekly_activity ?? [])
      : (data?.monthly_activity ?? []);
  const hasAnyApplications = (stats?.total_applications ?? 0) > 0;

  return (
    <AppShell>
      <div className="space-y-6">
        {/* Header & Date Filters */}
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Analytics Dashboard</h1>
            <p className="text-sm text-muted-foreground">
              Live job search metrics, conversion rates, and company breakdowns from your records.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button variant="outline" size="sm" onClick={() => applyPreset("month")}>
              This Month
            </Button>
            <Button variant="outline" size="sm" onClick={() => applyPreset("30d")}>
              Last 30 Days
            </Button>
            <Button variant="outline" size="sm" onClick={() => applyPreset("90d")}>
              Last 90 Days
            </Button>
            <Button variant="outline" size="sm" onClick={() => applyPreset("all")}>
              All Time
            </Button>
            <Link
              to="/applications"
              className="inline-flex h-8 items-center justify-center rounded-lg bg-primary px-3 text-xs font-medium text-primary-foreground shadow-[0_2px_10px_rgba(0,113,227,0.28),inset_0_1px_0_rgba(255,255,255,0.25)] transition-all hover:brightness-105"
            >
              Manage Applications
            </Link>
          </div>
        </div>

        <Card>
          <CardContent className="pt-6">
            <div className="flex flex-wrap items-end gap-4">
              <div className="space-y-1.5">
                <Label htmlFor="dashboard-start-date" className="text-xs">
                  Applied From
                </Label>
                <Input
                  id="dashboard-start-date"
                  type="date"
                  value={startDate}
                  onChange={(e) => setStartDate(e.target.value)}
                  className="w-44"
                />
              </div>

              <div className="space-y-1.5">
                <Label htmlFor="dashboard-end-date" className="text-xs">
                  Applied To
                </Label>
                <Input
                  id="dashboard-end-date"
                  type="date"
                  value={endDate}
                  onChange={(e) => setEndDate(e.target.value)}
                  className="w-44"
                />
              </div>

              <div className="flex items-center gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => void loadAnalytics()}
                  disabled={loading}
                >
                  <RefreshCw className={loading ? "animate-spin" : undefined} />
                  Refresh
                </Button>
                {startDate || endDate ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    onClick={() => applyPreset("all")}
                  >
                    Clear Dates
                  </Button>
                ) : null}
              </div>
            </div>
          </CardContent>
        </Card>

        {error ? (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <div className="flex flex-1 flex-wrap items-center justify-between gap-2">
              <span>{error}</span>
              <Button variant="outline" size="sm" onClick={() => void loadAnalytics()}>
                Retry
              </Button>
            </div>
          </Alert>
        ) : null}

        {loading && !data ? (
          <div className="space-y-6" aria-label="Loading dashboard">
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
              {Array.from({ length: 7 }).map((_, index) => (
                <Card key={index} className="p-5">
                  <div className="h-4 w-24 animate-pulse rounded bg-muted" />
                  <div className="mt-3 h-7 w-12 animate-pulse rounded bg-muted" />
                </Card>
              ))}
            </div>
            <Card className="p-12">
              <div className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>Calculating analytics from your records...</span>
              </div>
            </Card>
          </div>
        ) : stats ? (
          <>
            {/* 7 Required KPI Summary Cards */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Total Applications
                  </CardTitle>
                  <Layers className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-total-applications">
                    {stats.total_applications}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    This Month
                  </CardTitle>
                  <CalendarDays className="h-4 w-4 text-muted-foreground" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-this-month">
                    {stats.applications_this_month}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Under Review
                  </CardTitle>
                  <Clock className="h-4 w-4 text-amber-600" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-under-review">
                    {stats.under_review}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Interviews
                  </CardTitle>
                  <UserCheck className="h-4 w-4 text-blue-600" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-interviews">
                    {stats.interviews}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Selected
                  </CardTitle>
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-selected">
                    {stats.selected}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Rejected
                  </CardTitle>
                  <XCircle className="h-4 w-4 text-rose-600" />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-rejected">
                    {stats.rejected}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Follow-ups Due
                  </CardTitle>
                  <BellRing
                    className={
                      stats.follow_ups_due > 0
                        ? "h-4 w-4 text-amber-600"
                        : "h-4 w-4 text-muted-foreground"
                    }
                  />
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="stat-follow-ups-due">
                    {stats.follow_ups_due}
                  </p>
                </CardContent>
              </Card>
            </div>

            {!hasAnyApplications ? (
              <Card className="p-12 text-center">
                <div className="mx-auto flex max-w-md flex-col items-center space-y-3">
                  <div className="flex h-12 w-12 items-center justify-center rounded-full bg-muted text-muted-foreground">
                    <TrendingUp className="h-6 w-6" />
                  </div>
                  <h2 className="text-lg font-semibold">No application data for this range</h2>
                  <p className="text-sm text-muted-foreground">
                    {startDate || endDate
                      ? "No job applications match the selected date range. Clear or adjust your date filters to view analytics."
                      : "Add job applications to see your weekly activity, status distribution, conversion rate, and company insights."}
                  </p>
                  <div className="flex items-center gap-2">
                    {startDate || endDate ? (
                      <Button variant="outline" onClick={() => applyPreset("all")}>
                        Reset Date Filter
                      </Button>
                    ) : null}
                    <Link
                      to="/applications"
                      className="inline-flex h-9 items-center justify-center rounded-md bg-primary px-4 text-sm font-medium text-primary-foreground hover:bg-primary/90"
                    >
                      Go to Applications
                    </Link>
                  </div>
                </div>
              </Card>
            ) : (
              <>
                {/* Charts Grid */}
                <div className="grid gap-6 lg:grid-cols-2">
                  {/* 1. Weekly and Monthly Application Activity */}
                  <Card>
                    <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                      <div>
                        <CardTitle className="text-base">
                          Application Activity
                        </CardTitle>
                        <CardDescription>
                          {activityMode === "weekly"
                            ? "Applications submitted per week"
                            : "Applications submitted per month"}
                        </CardDescription>
                      </div>
                      <div className="inline-flex rounded-md border bg-muted/40 p-0.5">
                        <button
                          type="button"
                          onClick={() => setActivityMode("weekly")}
                          className={
                            activityMode === "weekly"
                              ? "rounded-xs bg-background px-2.5 py-1 text-xs font-medium shadow-xs"
                              : "px-2.5 py-1 text-xs text-muted-foreground hover:text-foreground"
                          }
                        >
                          Weekly
                        </button>
                        <button
                          type="button"
                          onClick={() => setActivityMode("monthly")}
                          className={
                            activityMode === "monthly"
                              ? "rounded-xs bg-background px-2.5 py-1 text-xs font-medium shadow-xs"
                              : "px-2.5 py-1 text-xs text-muted-foreground hover:text-foreground"
                          }
                        >
                          Monthly
                        </button>
                      </div>
                    </CardHeader>
                    <CardContent>
                      <div className="h-64 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart data={activitySeries}>
                            <CartesianGrid strokeDasharray="3 3" vertical={false} />
                            <XAxis
                              dataKey="label"
                              tick={{ fontSize: 12 }}
                              tickLine={false}
                              axisLine={false}
                            />
                            <YAxis
                              allowDecimals={false}
                              tick={{ fontSize: 12 }}
                              tickLine={false}
                              axisLine={false}
                            />
                            <Tooltip contentStyle={TOOLTIP_STYLE} />
                            <Bar
                              dataKey="count"
                              name="Applications"
                              fill="#0071e3"
                              radius={[6, 6, 0, 0]}
                            />
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </CardContent>
                  </Card>

                  {/* 2. Application Status Distribution */}
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">
                        Application Status Distribution
                      </CardTitle>
                      <CardDescription>
                        Current breakdown across all 9 application stages
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      <div className="h-64 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <BarChart
                            data={data?.status_distribution ?? []}
                            margin={{ bottom: 24 }}
                          >
                            <CartesianGrid strokeDasharray="3 3" vertical={false} />
                            <XAxis
                              dataKey="status"
                              tick={{ fontSize: 11 }}
                              interval={0}
                              angle={-25}
                              textAnchor="end"
                              tickLine={false}
                              axisLine={false}
                            />
                            <YAxis
                              allowDecimals={false}
                              tick={{ fontSize: 12 }}
                              tickLine={false}
                              axisLine={false}
                            />
                            <Tooltip
                              contentStyle={TOOLTIP_STYLE}
                              formatter={(value, _name, item) => [
                                `${value} (${item.payload.percentage}%)`,
                                "Applications",
                              ]}
                            />
                            <Bar dataKey="count" name="Applications" radius={[4, 4, 0, 0]}>
                              {(data?.status_distribution ?? []).map((entry) => (
                                <Cell
                                  key={entry.status}
                                  fill={STATUS_BAR_COLORS[entry.status]}
                                />
                              ))}
                            </Bar>
                          </BarChart>
                        </ResponsiveContainer>
                      </div>
                    </CardContent>
                  </Card>

                  {/* 3. Interview Conversion Rate */}
                  <Card>
                    <CardHeader className="flex flex-row items-start justify-between gap-4">
                      <div>
                        <CardTitle className="text-base">
                          Interview Conversion Rate
                        </CardTitle>
                        <CardDescription>
                          Share of applications reaching Interview or Selected stages
                        </CardDescription>
                      </div>
                      <Badge variant="secondary" className="text-sm font-semibold">
                        {stats.interview_conversion_rate}% Overall
                      </Badge>
                    </CardHeader>
                    <CardContent>
                      <div className="h-64 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <AreaChart data={data?.interview_conversion_trend ?? []}>
                            <CartesianGrid strokeDasharray="3 3" vertical={false} />
                            <XAxis
                              dataKey="label"
                              tick={{ fontSize: 12 }}
                              tickLine={false}
                              axisLine={false}
                            />
                            <YAxis
                              domain={[0, 100]}
                              unit="%"
                              tick={{ fontSize: 12 }}
                              tickLine={false}
                              axisLine={false}
                            />
                            <Tooltip
                              contentStyle={TOOLTIP_STYLE}
                              formatter={(value, _name, item) => [
                                `${value}% (${item.payload.interviews_reached}/${item.payload.total_applications})`,
                                "Conversion Rate",
                              ]}
                            />
                            <Area
                              type="monotone"
                              dataKey="conversion_rate"
                              name="Conversion Rate"
                              stroke="#059669"
                              fill="#10b981"
                              fillOpacity={0.2}
                              strokeWidth={2}
                            />
                          </AreaChart>
                        </ResponsiveContainer>
                      </div>
                    </CardContent>
                  </Card>

                  {/* 4. Company-wise Application Statistics */}
                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">
                        Company-wise Application Statistics
                      </CardTitle>
                      <CardDescription>
                        Top companies by volume and outcome breakdown
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      {(data?.company_stats.length ?? 0) === 0 ? (
                        <p className="py-12 text-center text-sm text-muted-foreground">
                          No company data available.
                        </p>
                      ) : (
                        <div className="h-64 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart data={data?.company_stats ?? []}>
                              <CartesianGrid strokeDasharray="3 3" vertical={false} />
                              <XAxis
                                dataKey="company_name"
                                tick={{ fontSize: 12 }}
                                tickLine={false}
                                axisLine={false}
                              />
                              <YAxis
                                allowDecimals={false}
                                tick={{ fontSize: 12 }}
                                tickLine={false}
                                axisLine={false}
                              />
                              <Tooltip contentStyle={TOOLTIP_STYLE} />
                              <Legend />
                              <Bar
                                dataKey="total_applications"
                                name="Total"
                                fill="#475569"
                                radius={[6, 6, 0, 0]}
                              />
                              <Bar
                                dataKey="interviews"
                                name="Interview"
                                fill="#0071e3"
                                radius={[6, 6, 0, 0]}
                              />
                              <Bar
                                dataKey="selected"
                                name="Selected"
                                fill="#059669"
                                radius={[4, 4, 0, 0]}
                              />
                              <Bar
                                dataKey="rejected"
                                name="Rejected"
                                fill="#e11d48"
                                radius={[4, 4, 0, 0]}
                              />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      )}
                    </CardContent>
                  </Card>
                </div>

                {/* 5. Job Role-wise Statistics & Follow-ups Due */}
                <div className="grid gap-6 lg:grid-cols-3">
                  <Card className="lg:col-span-2">
                    <CardHeader>
                      <CardTitle className="text-base">
                        Job Role-wise Statistics
                      </CardTitle>
                      <CardDescription>
                        Most targeted roles and interview progress
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      {(data?.role_stats.length ?? 0) === 0 ? (
                        <p className="py-12 text-center text-sm text-muted-foreground">
                          No role statistics available.
                        </p>
                      ) : (
                        <div className="h-72 w-full">
                          <ResponsiveContainer width="100%" height="100%">
                            <BarChart
                              data={data?.role_stats ?? []}
                              layout="vertical"
                              margin={{ left: 20 }}
                            >
                              <CartesianGrid strokeDasharray="3 3" horizontal={false} />
                              <XAxis
                                type="number"
                                allowDecimals={false}
                                tick={{ fontSize: 12 }}
                                tickLine={false}
                                axisLine={false}
                              />
                              <YAxis
                                type="category"
                                dataKey="role_title"
                                width={150}
                                tick={{ fontSize: 12 }}
                                tickLine={false}
                                axisLine={false}
                              />
                              <Tooltip contentStyle={TOOLTIP_STYLE} />
                              <Legend />
                              <Bar
                                dataKey="total_applications"
                                name="Applications"
                                fill="#0891b2"
                                radius={[0, 6, 6, 0]}
                              />
                              <Bar
                                dataKey="interviews_reached"
                                name="Interviews Reached"
                                fill="#059669"
                                radius={[0, 4, 4, 0]}
                              />
                            </BarChart>
                          </ResponsiveContainer>
                        </div>
                      )}
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-base">Follow-ups Due</CardTitle>
                      <CardDescription>
                        Active applications with follow-up dates due or overdue
                      </CardDescription>
                    </CardHeader>
                    <CardContent>
                      {(data?.follow_ups_due_items.length ?? 0) === 0 ? (
                        <p className="py-8 text-center text-sm text-muted-foreground">
                          No follow-ups due right now.
                        </p>
                      ) : (
                        <ul className="space-y-3">
                          {data?.follow_ups_due_items.map((item) => (
                            <li
                              key={item.id}
                              className="rounded-lg border p-3 text-sm"
                            >
                              <div className="flex items-start justify-between gap-2">
                                <div className="min-w-0">
                                  <p className="truncate font-medium">
                                    {item.job_title}
                                  </p>
                                  <p className="text-xs text-muted-foreground">
                                    {item.company_name}
                                  </p>
                                </div>
                                <StatusBadge status={item.status} />
                              </div>
                              <p className="mt-2 text-xs font-medium text-amber-700 dark:text-amber-300">
                                Due: {item.follow_up_at}
                              </p>
                            </li>
                          ))}
                        </ul>
                      )}
                    </CardContent>
                  </Card>
                </div>
              </>
            )}
          </>
        ) : null}
      </div>
    </AppShell>
  );
}

