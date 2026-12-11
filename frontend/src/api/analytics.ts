import { apiClient } from "@/api/client";
import type { ApplicationStatus } from "@/api/applications";

export interface DashboardStats {
  total_applications: number;
  applications_this_month: number;
  under_review: number;
  interviews: number;
  selected: number;
  rejected: number;
  follow_ups_due: number;
  interview_conversion_rate: number;
}

export interface ActivityPoint {
  period: string;
  label: string;
  count: number;
}

export interface StatusDistributionItem {
  status: ApplicationStatus;
  count: number;
  percentage: number;
}

export interface ConversionTrendPoint {
  period: string;
  label: string;
  total_applications: number;
  interviews_reached: number;
  conversion_rate: number;
}

export interface CompanyStatItem {
  company_id: string;
  company_name: string;
  total_applications: number;
  interviews: number;
  selected: number;
  rejected: number;
}

export interface RoleStatItem {
  role_title: string;
  total_applications: number;
  interviews_reached: number;
  selected: number;
}

export interface FollowUpDueItem {
  id: string;
  company_name: string;
  job_title: string;
  status: ApplicationStatus;
  follow_up_at: string;
  applied_at: string;
}

export interface DashboardAnalyticsResponse {
  start_date: string | null;
  end_date: string | null;
  stats: DashboardStats;
  weekly_activity: ActivityPoint[];
  monthly_activity: ActivityPoint[];
  status_distribution: StatusDistributionItem[];
  interview_conversion_trend: ConversionTrendPoint[];
  company_stats: CompanyStatItem[];
  role_stats: RoleStatItem[];
  follow_ups_due_items: FollowUpDueItem[];
}

export async function getDashboardAnalytics(params?: {
  start_date?: string;
  end_date?: string;
}): Promise<DashboardAnalyticsResponse> {
  const query: Record<string, string> = {};
  if (params?.start_date) query.start_date = params.start_date;
  if (params?.end_date) query.end_date = params.end_date;

  const response = await apiClient.get<DashboardAnalyticsResponse>("/analytics/dashboard", {
    params: query,
  });
  return response.data;
}

