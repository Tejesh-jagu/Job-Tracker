import { useCallback, useEffect, useState, type FormEvent } from "react";
import {
  AlertCircle,
  Bell,
  CalendarClock,
  Check,
  Clock,
  Lightbulb,
  Loader2,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { listApplications, type JobApplication } from "@/api/applications";
import { extractApiErrorMessage } from "@/api/client";
import {
  completeReminder,
  createInterview,
  createReminder,
  deleteInterview,
  deleteReminder,
  getInsights,
  listReminders,
  updateReminder,
  type InsightsSummaryResponse,
  type Reminder,
  type ReminderType,
} from "@/api/reminders";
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";

const REMINDER_TYPES: Array<{ value: ReminderType; label: string }> = [
  { value: "follow_up", label: "Follow-up" },
  { value: "interview_prep", label: "Interview Prep" },
  { value: "check_in", label: "Status Check-in" },
  { value: "thank_you", label: "Thank You Note" },
  { value: "custom", label: "Custom" },
];

type ReminderFilterTab = "open" | "overdue" | "completed" | "all";

function toLocalDateTimeInput(isoString?: string): string {
  const date = isoString ? new Date(isoString) : new Date(Date.now() + 24 * 60 * 60 * 1000);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(
    date.getHours(),
  )}:${pad(date.getMinutes())}`;
}

export function RemindersPage() {
  const [staleDays, setStaleDays] = useState(14);
  const [reminderTab, setReminderTab] = useState<ReminderFilterTab>("open");

  const [insights, setInsights] = useState<InsightsSummaryResponse | null>(null);
  const [reminders, setReminders] = useState<Reminder[]>([]);
  const [applications, setApplications] = useState<JobApplication[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Reminder create/edit modal state
  const [remModalOpen, setRemModalOpen] = useState(false);
  const [editingReminder, setEditingReminder] = useState<Reminder | null>(null);
  const [remAppId, setRemAppId] = useState("");
  const [remTitle, setRemTitle] = useState("");
  const [remType, setRemType] = useState<ReminderType>("follow_up");
  const [remDueAt, setRemDueAt] = useState(toLocalDateTimeInput());
  const [remNote, setRemNote] = useState("");
  const [remError, setRemError] = useState<string | null>(null);
  const [savingRem, setSavingRem] = useState(false);

  // Interview modal state
  const [ivModalOpen, setIvModalOpen] = useState(false);
  const [ivAppId, setIvAppId] = useState("");
  const [ivRound, setIvRound] = useState("");
  const [ivScheduledAt, setIvScheduledAt] = useState(toLocalDateTimeInput());
  const [ivLocation, setIvLocation] = useState("");
  const [ivNotes, setIvNotes] = useState("");
  const [ivError, setIvError] = useState<string | null>(null);
  const [savingIv, setSavingIv] = useState(false);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [insightsRes, remList, appsRes] = await Promise.all([
        getInsights(staleDays),
        listReminders(reminderTab),
        listApplications({ page: 1, page_size: 100 }),
      ]);
      setInsights(insightsRes);
      setReminders(remList);
      setApplications(appsRes.items);
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to load reminders and recommendations."));
    } finally {
      setLoading(false);
    }
  }, [staleDays, reminderTab]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const openNewReminder = (prefill?: { applicationId?: string; title?: string }) => {
    setEditingReminder(null);
    setRemAppId(prefill?.applicationId || applications[0]?.id || "");
    setRemTitle(prefill?.title || "");
    setRemType("follow_up");
    setRemDueAt(toLocalDateTimeInput());
    setRemNote("");
    setRemError(null);
    setRemModalOpen(true);
  };

  const openEditReminder = (rem: Reminder) => {
    setEditingReminder(rem);
    setRemAppId(rem.application_id);
    setRemTitle(rem.title);
    setRemType(rem.reminder_type);
    setRemDueAt(toLocalDateTimeInput(rem.due_at));
    setRemNote(rem.note ?? "");
    setRemError(null);
    setRemModalOpen(true);
  };

  const handleSaveReminder = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setRemError(null);
    if (!remTitle.trim()) {
      setRemError("Reminder title is required.");
      return;
    }
    if (!editingReminder && !remAppId) {
      setRemError("Please select a job application.");
      return;
    }
    if (!remDueAt) {
      setRemError("Due date and time are required.");
      return;
    }

    setSavingRem(true);
    try {
      const dueIso = new Date(remDueAt).toISOString();
      if (editingReminder) {
        await updateReminder(editingReminder.id, {
          title: remTitle.trim(),
          note: remNote.trim() || null,
          reminder_type: remType,
          due_at: dueIso,
        });
      } else {
        await createReminder({
          application_id: remAppId,
          title: remTitle.trim(),
          note: remNote.trim() || null,
          reminder_type: remType,
          due_at: dueIso,
        });
      }
      setRemModalOpen(false);
      await loadData();
    } catch (err) {
      setRemError(extractApiErrorMessage(err, "Unable to save reminder."));
    } finally {
      setSavingRem(false);
    }
  };

  const handleCompleteReminder = async (reminderId: string) => {
    setError(null);
    try {
      await completeReminder(reminderId);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to mark reminder completed."));
    }
  };

  const handleDeleteReminder = async (reminderId: string) => {
    setError(null);
    try {
      await deleteReminder(reminderId);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to delete reminder."));
    }
  };

  const openScheduleInterview = () => {
    setIvAppId(applications[0]?.id || "");
    setIvRound("");
    setIvScheduledAt(toLocalDateTimeInput());
    setIvLocation("");
    setIvNotes("");
    setIvError(null);
    setIvModalOpen(true);
  };

  const handleSaveInterview = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setIvError(null);
    if (!ivAppId || !ivRound.trim() || !ivScheduledAt) {
      setIvError("Application, round name, and date/time are required.");
      return;
    }

    setSavingIv(true);
    try {
      await createInterview({
        application_id: ivAppId,
        round_name: ivRound.trim(),
        scheduled_at: new Date(ivScheduledAt).toISOString(),
        location_or_url: ivLocation.trim() || null,
        notes: ivNotes.trim() || null,
      });
      setIvModalOpen(false);
      await loadData();
    } catch (err) {
      setIvError(extractApiErrorMessage(err, "Unable to schedule interview."));
    } finally {
      setSavingIv(false);
    }
  };

  const handleDeleteInterview = async (interviewId: string) => {
    setError(null);
    try {
      await deleteInterview(interviewId);
      await loadData();
    } catch (err) {
      setError(extractApiErrorMessage(err, "Unable to delete interview."));
    }
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              Reminders & Recommendations
            </h1>
            <p className="text-sm text-muted-foreground">
              Rule-based next actions, overdue follow-ups, stale applications, and interview prep.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant="outline"
              onClick={openScheduleInterview}
              disabled={applications.length === 0}
            >
              <CalendarClock />
              Schedule Interview
            </Button>
            <Button
              onClick={() => openNewReminder()}
              disabled={applications.length === 0}
            >
              <Plus />
              Add Reminder
            </Button>
          </div>
        </div>

        {error ? (
          <Alert variant="destructive">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </Alert>
        ) : null}

        {loading && !insights ? (
          <Card className="p-12">
            <div className="flex items-center justify-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>Analyzing your applications and reminders...</span>
            </div>
          </Card>
        ) : insights ? (
          <>
            {/* Outcome Rates & Alert Counters */}
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Overdue Reminders
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-rose-600" data-testid="overdue-count">
                    {insights.overdue_reminders.length}
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Interview Rate
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold" data-testid="interview-rate">
                    {insights.rates.interview_rate}%
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {insights.rates.interview_count} of {insights.rates.total_applications} apps
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Selection Rate
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-emerald-600" data-testid="selection-rate">
                    {insights.rates.selection_rate}%
                  </p>
                  <p className="text-xs text-muted-foreground">
                    {insights.rates.selection_count} selected ({insights.rates.interview_to_selection_rate}% from interviews)
                  </p>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-xs font-medium text-muted-foreground">
                    Stale Applications ({insights.stale_days}+ days)
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <p className="text-2xl font-bold text-amber-600" data-testid="stale-count">
                    {insights.stale_applications.length}
                  </p>
                </CardContent>
              </Card>
            </div>

            {/* Recommended Follow-Up Actions */}
            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2 text-base">
                  <Lightbulb className="h-4 w-4 text-amber-500" />
                  Recommended Follow-Up Actions
                </CardTitle>
                <CardDescription>
                  Generated using transparent rules from your reminders, interviews, and application history.
                </CardDescription>
              </CardHeader>
              <CardContent>
                {insights.recommendations.length === 0 ? (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    You are all caught up—no pending action recommendations right now.
                  </p>
                ) : (
                  <div className="space-y-3">
                    {insights.recommendations.map((rec) => (
                      <div
                        key={rec.id}
                        className="flex flex-col justify-between gap-3 rounded-lg border p-4 sm:flex-row sm:items-center"
                      >
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <Badge
                              variant={
                                rec.priority === "high"
                                  ? "destructive"
                                  : rec.priority === "medium"
                                    ? "warning"
                                    : "secondary"
                              }
                            >
                              {rec.priority}
                            </Badge>
                            <h3 className="text-sm font-semibold">{rec.title}</h3>
                          </div>
                          <p className="text-xs text-muted-foreground">{rec.reason}</p>
                          <p className="text-xs font-medium text-foreground">
                            Next step: {rec.suggested_action}
                          </p>
                        </div>

                        <div className="flex shrink-0 items-center gap-2">
                          {rec.reminder_id ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() => void handleCompleteReminder(rec.reminder_id!)}
                            >
                              <Check />
                              Mark Completed
                            </Button>
                          ) : rec.application_id ? (
                            <Button
                              size="sm"
                              variant="outline"
                              onClick={() =>
                                openNewReminder({
                                  applicationId: rec.application_id!,
                                  title: `Follow up: ${rec.company_name ?? ""} ${rec.job_title ?? ""}`.trim(),
                                })
                              }
                            >
                              <Plus />
                              Create Reminder
                            </Button>
                          ) : null}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>

            {/* Follow-Up Reminders & Upcoming Interviews */}
            <div className="grid gap-6 lg:grid-cols-3">
              <Card className="lg:col-span-2">
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <CardTitle className="flex items-center gap-2 text-base">
                      <Bell className="h-4 w-4 text-muted-foreground" />
                      Follow-Up Reminders
                    </CardTitle>
                    <CardDescription>
                      Manage scheduled follow-ups and overdue reminders
                    </CardDescription>
                  </div>
                  <div className="inline-flex rounded-md border bg-muted/40 p-0.5">
                    {(["open", "overdue", "completed", "all"] as const).map((tab) => (
                      <button
                        key={tab}
                        type="button"
                        onClick={() => setReminderTab(tab)}
                        className={
                          reminderTab === tab
                            ? "rounded-xs bg-background px-2.5 py-1 text-xs font-medium capitalize shadow-xs"
                            : "px-2.5 py-1 text-xs capitalize text-muted-foreground hover:text-foreground"
                        }
                      >
                        {tab}
                      </button>
                    ))}
                  </div>
                </CardHeader>
                <CardContent>
                  {reminders.length === 0 ? (
                    <p className="py-8 text-center text-sm text-muted-foreground">
                      No {reminderTab === "all" ? "" : reminderTab} reminders found.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {reminders.map((rem) => (
                        <li
                          key={rem.id}
                          className="flex flex-col justify-between gap-3 rounded-lg border p-3.5 sm:flex-row sm:items-center"
                        >
                          <div className="space-y-1">
                            <div className="flex flex-wrap items-center gap-2">
                              <span className="font-medium text-sm">{rem.title}</span>
                              <Badge
                                variant={
                                  rem.status === "completed"
                                    ? "success"
                                    : rem.is_overdue
                                      ? "destructive"
                                      : "secondary"
                                }
                              >
                                {rem.is_overdue ? "Overdue" : rem.status}
                              </Badge>
                            </div>
                            <p className="text-xs text-muted-foreground">
                              {rem.company_name} — {rem.job_title} • Due{" "}
                              {new Date(rem.due_at).toLocaleString()}
                            </p>
                            {rem.note ? (
                              <p className="text-xs text-muted-foreground">{rem.note}</p>
                            ) : null}
                          </div>

                          <div className="flex shrink-0 items-center gap-1">
                            {rem.status !== "completed" ? (
                              <Button
                                size="sm"
                                variant="outline"
                                onClick={() => void handleCompleteReminder(rem.id)}
                                aria-label={`Complete ${rem.title}`}
                              >
                                <Check />
                                Complete
                              </Button>
                            ) : null}
                            <Button
                              size="icon"
                              variant="ghost"
                              onClick={() => openEditReminder(rem)}
                              aria-label={`Edit ${rem.title}`}
                            >
                              <Pencil className="h-4 w-4" />
                            </Button>
                            <Button
                              size="icon"
                              variant="ghost"
                              onClick={() => void handleDeleteReminder(rem.id)}
                              className="text-destructive hover:bg-destructive/10 hover:text-destructive"
                              aria-label={`Delete ${rem.title}`}
                            >
                              <Trash2 className="h-4 w-4" />
                            </Button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="flex items-center gap-2 text-base">
                    <CalendarClock className="h-4 w-4 text-blue-600" />
                    Upcoming Interviews
                  </CardTitle>
                  <CardDescription>Scheduled interview rounds ahead</CardDescription>
                </CardHeader>
                <CardContent>
                  {insights.upcoming_interviews.length === 0 ? (
                    <p className="py-8 text-center text-sm text-muted-foreground">
                      No upcoming interviews scheduled.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {insights.upcoming_interviews.map((iv) => (
                        <li key={iv.id} className="rounded-lg border p-3 text-sm">
                          <div className="flex items-start justify-between gap-2">
                            <div>
                              <p className="font-semibold">{iv.round_name}</p>
                              <p className="text-xs text-muted-foreground">
                                {iv.company_name} — {iv.job_title}
                              </p>
                            </div>
                            <Button
                              size="icon"
                              variant="ghost"
                              onClick={() => void handleDeleteInterview(iv.id)}
                              className="h-7 w-7 text-destructive hover:bg-destructive/10"
                              aria-label={`Delete ${iv.round_name}`}
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                            </Button>
                          </div>
                          <p className="mt-2 flex items-center gap-1 text-xs font-medium text-blue-700 dark:text-blue-300">
                            <Clock className="h-3.5 w-3.5" />
                            {new Date(iv.scheduled_at).toLocaleString()}
                          </p>
                          {iv.location_or_url ? (
                            <p className="mt-1 truncate text-xs text-muted-foreground">
                              {iv.location_or_url}
                            </p>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            </div>

            {/* Stale Applications & Weekly Activity */}
            <div className="grid gap-6 lg:grid-cols-2">
              <Card>
                <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <CardTitle className="text-base">
                      Applications Without Updates
                    </CardTitle>
                    <CardDescription>
                      Active applications untouched for {staleDays}+ days
                    </CardDescription>
                  </div>
                  <div className="flex items-center gap-2">
                    <Label htmlFor="stale-days-select" className="text-xs text-muted-foreground">
                      Period:
                    </Label>
                    <Select
                      id="stale-days-select"
                      className="w-28"
                      value={String(staleDays)}
                      onChange={(e) => setStaleDays(Number(e.target.value))}
                    >
                      <option value="7">7 days</option>
                      <option value="14">14 days</option>
                      <option value="21">21 days</option>
                      <option value="30">30 days</option>
                    </Select>
                  </div>
                </CardHeader>
                <CardContent>
                  {insights.stale_applications.length === 0 ? (
                    <p className="py-8 text-center text-sm text-muted-foreground">
                      No applications have gone {staleDays}+ days without an update.
                    </p>
                  ) : (
                    <ul className="space-y-3">
                      {insights.stale_applications.map((app) => (
                        <li
                          key={app.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border p-3 text-sm"
                        >
                          <div>
                            <div className="flex items-center gap-2">
                              <span className="font-medium">{app.job_title}</span>
                              <StatusBadge status={app.status} />
                            </div>
                            <p className="text-xs text-muted-foreground">
                              {app.company_name} • {app.days_without_update} days since last update
                            </p>
                          </div>
                          <Button
                            size="sm"
                            variant="outline"
                            onClick={() =>
                              openNewReminder({
                                applicationId: app.id,
                                title: `Follow up with ${app.company_name}`,
                              })
                            }
                          >
                            <Plus />
                            Remind
                          </Button>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-base">Weekly Application Activity</CardTitle>
                  <CardDescription>Applications submitted over recent weeks</CardDescription>
                </CardHeader>
                <CardContent>
                  <div className="h-60 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={insights.weekly_activity}>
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
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--popover)",
                            borderColor: "var(--border)",
                            color: "var(--popover-foreground)",
                            borderRadius: "12px",
                            fontSize: "12px",
                          }}
                        />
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
            </div>

            {/* Job Title Results Comparison */}
            <Card>
              <CardHeader>
                <CardTitle className="text-base">Results by Job Title</CardTitle>
                <CardDescription>
                  Compare interview and selection rates across the roles you target
                </CardDescription>
              </CardHeader>
              <CardContent>
                {insights.job_title_comparison.length === 0 ? (
                  <p className="py-6 text-center text-sm text-muted-foreground">
                    Add applications to compare outcomes by job title.
                  </p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="border-b text-xs font-semibold uppercase text-muted-foreground">
                        <tr>
                          <th className="py-2.5 pr-4">Job Title</th>
                          <th className="px-3 py-2.5">Applications</th>
                          <th className="px-3 py-2.5">Interviews</th>
                          <th className="px-3 py-2.5">Selected</th>
                          <th className="px-3 py-2.5">Rejected</th>
                          <th className="px-3 py-2.5">Interview Rate</th>
                          <th className="pl-3 py-2.5">Selection Rate</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y">
                        {insights.job_title_comparison.map((row) => (
                          <tr key={row.role_title}>
                            <td className="py-2.5 pr-4 font-medium">{row.role_title}</td>
                            <td className="px-3 py-2.5">{row.total_applications}</td>
                            <td className="px-3 py-2.5">{row.interviews_reached}</td>
                            <td className="px-3 py-2.5">{row.selected_count}</td>
                            <td className="px-3 py-2.5">{row.rejected_count}</td>
                            <td className="px-3 py-2.5 font-medium">{row.interview_rate}%</td>
                            <td className="pl-3 py-2.5 font-medium">{row.selection_rate}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </>
        ) : null}
      </div>

      {/* Add / Edit Reminder Modal */}
      <Dialog open={remModalOpen} onOpenChange={setRemModalOpen}>
        <DialogContent className="max-w-lg" onClose={() => setRemModalOpen(false)}>
          <DialogHeader>
            <DialogTitle>
              {editingReminder ? "Edit Follow-Up Reminder" : "Create Follow-Up Reminder"}
            </DialogTitle>
            <DialogDescription>
              Schedule a follow-up check-in or interview preparation reminder.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSaveReminder} noValidate className="space-y-4">
            {remError ? (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{remError}</span>
              </Alert>
            ) : null}

            {!editingReminder ? (
              <div className="space-y-1.5">
                <Label htmlFor="rem-application">Application *</Label>
                <Select
                  id="rem-application"
                  value={remAppId}
                  onChange={(e) => setRemAppId(e.target.value)}
                >
                  {applications.map((app) => (
                    <option key={app.id} value={app.id}>
                      {app.company.name} — {app.job_title}
                    </option>
                  ))}
                </Select>
              </div>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="rem-title">Title *</Label>
              <Input
                id="rem-title"
                placeholder="e.g. Follow up with recruiter"
                value={remTitle}
                onChange={(e) => setRemTitle(e.target.value)}
              />
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="rem-type">Type</Label>
                <Select
                  id="rem-type"
                  value={remType}
                  onChange={(e) => setRemType(e.target.value as ReminderType)}
                >
                  {REMINDER_TYPES.map((rt) => (
                    <option key={rt.value} value={rt.value}>
                      {rt.label}
                    </option>
                  ))}
                </Select>
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="rem-due-at">Due Date & Time *</Label>
                <Input
                  id="rem-due-at"
                  type="datetime-local"
                  value={remDueAt}
                  onChange={(e) => setRemDueAt(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="rem-note">Notes</Label>
              <Textarea
                id="rem-note"
                placeholder="Topics or questions to include in your follow-up..."
                value={remNote}
                onChange={(e) => setRemNote(e.target.value)}
              />
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setRemModalOpen(false)}
                disabled={savingRem}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={savingRem}>
                {savingRem ? (
                  <>
                    <Loader2 className="animate-spin" />
                    Saving...
                  </>
                ) : editingReminder ? (
                  "Save Changes"
                ) : (
                  "Create Reminder"
                )}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>

      {/* Schedule Interview Modal */}
      <Dialog open={ivModalOpen} onOpenChange={setIvModalOpen}>
        <DialogContent className="max-w-lg" onClose={() => setIvModalOpen(false)}>
          <DialogHeader>
            <DialogTitle>Schedule Interview Round</DialogTitle>
            <DialogDescription>
              Track upcoming interview rounds and trigger interview prep recommendations.
            </DialogDescription>
          </DialogHeader>

          <form onSubmit={handleSaveInterview} noValidate className="space-y-4">
            {ivError ? (
              <Alert variant="destructive">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{ivError}</span>
              </Alert>
            ) : null}

            <div className="space-y-1.5">
              <Label htmlFor="iv-application">Application *</Label>
              <Select
                id="iv-application"
                value={ivAppId}
                onChange={(e) => setIvAppId(e.target.value)}
              >
                {applications.map((app) => (
                  <option key={app.id} value={app.id}>
                    {app.company.name} — {app.job_title}
                  </option>
                ))}
              </Select>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              <div className="space-y-1.5">
                <Label htmlFor="iv-round">Round Name *</Label>
                <Input
                  id="iv-round"
                  placeholder="e.g. Technical Screen"
                  value={ivRound}
                  onChange={(e) => setIvRound(e.target.value)}
                />
              </div>
              <div className="space-y-1.5">
                <Label htmlFor="iv-scheduled-at">Date & Time *</Label>
                <Input
                  id="iv-scheduled-at"
                  type="datetime-local"
                  value={ivScheduledAt}
                  onChange={(e) => setIvScheduledAt(e.target.value)}
                />
              </div>
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="iv-location">Meeting Link or Location</Label>
              <Input
                id="iv-location"
                placeholder="https://meet.google.com/..."
                value={ivLocation}
                onChange={(e) => setIvLocation(e.target.value)}
              />
            </div>

            <div className="space-y-1.5">
              <Label htmlFor="iv-notes">Prep Notes</Label>
              <Textarea
                id="iv-notes"
                placeholder="Interviewer names, topics..."
                value={ivNotes}
                onChange={(e) => setIvNotes(e.target.value)}
              />
            </div>

            <DialogFooter>
              <Button
                type="button"
                variant="outline"
                onClick={() => setIvModalOpen(false)}
                disabled={savingIv}
              >
                Cancel
              </Button>
              <Button type="submit" disabled={savingIv}>
                {savingIv ? (
                  <>
                    <Loader2 className="animate-spin" />
                    Scheduling...
                  </>
                ) : (
                  "Schedule Interview"
                )}
              </Button>
            </DialogFooter>
          </form>
        </DialogContent>
      </Dialog>
    </AppShell>
  );
}

