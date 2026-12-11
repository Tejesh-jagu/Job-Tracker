import type { ActivityPoint } from "@/api/analytics";
import type { ApplicationStatus } from "@/api/applications";
import { apiClient } from "@/api/client";

export type ReminderType = "follow_up" | "interview_prep" | "check_in" | "thank_you" | "custom";
export type ReminderStatus = "pending" | "overdue" | "completed";
export type InterviewStatus = "scheduled" | "completed" | "cancelled";

export interface Reminder {
  id: string;
  application_id: string;
  company_name: string;
  job_title: string;
  application_status: ApplicationStatus;
  title: string;
  note: string | null;
  reminder_type: ReminderType;
  due_at: string;
  status: ReminderStatus;
  is_overdue: boolean;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface ReminderCreatePayload {
  application_id: string;
  title: string;
  note?: string | null;
  reminder_type?: ReminderType;
  due_at: string;
}

export interface ReminderUpdatePayload {
  title?: string;
  note?: string | null;
  reminder_type?: ReminderType;
  due_at?: string;
  status?: ReminderStatus;
}

export interface Interview {
  id: string;
  application_id: string;
  company_name: string;
  job_title: string;
  application_status: ApplicationStatus;
  round_name: string;
  scheduled_at: string;
  location_or_url: string | null;
  notes: string | null;
  status: InterviewStatus;
  created_at: string;
}

export interface InterviewCreatePayload {
  application_id: string;
  round_name: string;
  scheduled_at: string;
  location_or_url?: string | null;
  notes?: string | null;
}

export interface StaleApplicationItem {
  id: string;
  company_name: string;
  job_title: string;
  status: ApplicationStatus;
  applied_at: string;
  last_updated_at: string;
  days_without_update: number;
  has_open_reminder: boolean;
}

export interface JobTitleOutcomeItem {
  role_title: string;
  total_applications: number;
  interviews_reached: number;
  selected_count: number;
  rejected_count: number;
  interview_rate: number;
  selection_rate: number;
}

export interface OutcomeRatesSummary {
  total_applications: number;
  interview_count: number;
  selection_count: number;
  interview_rate: number;
  selection_rate: number;
  interview_to_selection_rate: number;
}

export interface ActionRecommendation {
  id: string;
  rule_code: string;
  priority: "high" | "medium" | "low";
  title: string;
  reason: string;
  suggested_action: string;
  application_id: string | null;
  reminder_id: string | null;
  company_name: string | null;
  job_title: string | null;
}

export interface InsightsSummaryResponse {
  stale_days: number;
  overdue_reminders: Reminder[];
  upcoming_reminders: Reminder[];
  stale_applications: StaleApplicationItem[];
  upcoming_interviews: Interview[];
  weekly_activity: ActivityPoint[];
  rates: OutcomeRatesSummary;
  job_title_comparison: JobTitleOutcomeItem[];
  recommendations: ActionRecommendation[];
}

export async function getInsights(staleDays = 14): Promise<InsightsSummaryResponse> {
  const response = await apiClient.get<InsightsSummaryResponse>("/reminders/insights", {
    params: { stale_days: staleDays },
  });
  return response.data;
}

export async function listReminders(
  filter: "all" | "overdue" | "pending" | "completed" | "open" = "all",
): Promise<Reminder[]> {
  const response = await apiClient.get<Reminder[]>("/reminders", {
    params: { filter },
  });
  return response.data;
}

export async function createReminder(payload: ReminderCreatePayload): Promise<Reminder> {
  const response = await apiClient.post<Reminder>("/reminders", payload);
  return response.data;
}

export async function updateReminder(
  reminderId: string,
  payload: ReminderUpdatePayload,
): Promise<Reminder> {
  const response = await apiClient.patch<Reminder>(`/reminders/${reminderId}`, payload);
  return response.data;
}

export async function completeReminder(reminderId: string): Promise<Reminder> {
  const response = await apiClient.post<Reminder>(`/reminders/${reminderId}/complete`);
  return response.data;
}

export async function deleteReminder(reminderId: string): Promise<void> {
  await apiClient.delete(`/reminders/${reminderId}`);
}

export async function createInterview(payload: InterviewCreatePayload): Promise<Interview> {
  const response = await apiClient.post<Interview>("/reminders/interviews", payload);
  return response.data;
}

export async function deleteInterview(interviewId: string): Promise<void> {
  await apiClient.delete(`/reminders/interviews/${interviewId}`);
}

