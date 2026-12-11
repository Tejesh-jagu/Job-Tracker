import { apiClient } from "@/api/client";
import type { CompanySummary } from "@/api/companies";

export const APPLICATION_STATUSES = [
  "Applied",
  "Received",
  "Under Review",
  "Shortlisted",
  "Interview",
  "Selected",
  "Rejected",
  "Withdrawn",
  "No Response",
] as const;

export type ApplicationStatus = (typeof APPLICATION_STATUSES)[number];

export const JOB_TYPES = [
  "Full-time",
  "Part-time",
  "Contract",
  "Internship",
  "Freelance",
] as const;

export type JobType = (typeof JOB_TYPES)[number];

export const WORK_MODES = ["Remote", "Hybrid", "Onsite"] as const;

export type WorkMode = (typeof WORK_MODES)[number];

export interface StatusHistoryEntry {
  id: string;
  application_id: string;
  from_status: ApplicationStatus | null;
  to_status: ApplicationStatus;
  note: string | null;
  changed_at: string;
}

export interface DuplicateApplicationMatch {
  id: string;
  company_name: string;
  job_title: string;
  status: ApplicationStatus;
  applied_at: string;
  job_url: string | null;
  match_reason: string;
}

export interface DuplicateCheckResponse {
  has_duplicates: boolean;
  matches: DuplicateApplicationMatch[];
}

export interface JobApplication {
  id: string;
  company_id: string;
  company: CompanySummary;
  job_title: string;
  status: ApplicationStatus;
  job_type: JobType;
  work_mode: WorkMode;
  location: string | null;
  salary_min: number | null;
  salary_max: number | null;
  currency: string;
  career_url: string | null;
  job_url: string | null;
  resume_version: string | null;
  applied_at: string;
  follow_up_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  potential_duplicates?: DuplicateApplicationMatch[];
}

export interface JobApplicationDetail extends JobApplication {
  status_history: StatusHistoryEntry[];
}

export interface JobApplicationListResponse {
  items: JobApplication[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface ListApplicationsParams {
  q?: string;
  status?: ApplicationStatus | "";
  job_type?: JobType | "";
  applied_from?: string;
  applied_to?: string;
  sort?: "applied_desc" | "applied_asc";
  page?: number;
  page_size?: number;
}

export interface CreateApplicationPayload {
  company_id?: string | null;
  company_name?: string | null;
  company_careers_url?: string | null;
  job_title: string;
  status: ApplicationStatus;
  job_type: JobType;
  work_mode: WorkMode;
  location?: string | null;
  salary_min?: number | null;
  salary_max?: number | null;
  currency?: string;
  career_url?: string | null;
  job_url?: string | null;
  resume_version?: string | null;
  applied_at?: string | null;
  follow_up_at?: string | null;
  notes?: string | null;
  status_note?: string | null;
}

export interface UpdateApplicationPayload {
  company_id?: string;
  job_title?: string;
  status?: ApplicationStatus;
  job_type?: JobType;
  work_mode?: WorkMode;
  location?: string | null;
  salary_min?: number | null;
  salary_max?: number | null;
  currency?: string;
  career_url?: string | null;
  job_url?: string | null;
  resume_version?: string | null;
  applied_at?: string;
  follow_up_at?: string | null;
  notes?: string | null;
  status_note?: string | null;
}

export async function listApplications(
  params: ListApplicationsParams = {},
): Promise<JobApplicationListResponse> {
  const query: Record<string, string | number> = {
    sort: params.sort ?? "applied_desc",
    page: params.page ?? 1,
    page_size: params.page_size ?? 20,
  };
  if (params.q?.trim()) query.q = params.q.trim();
  if (params.status) query.status = params.status;
  if (params.job_type) query.job_type = params.job_type;
  if (params.applied_from) query.applied_from = params.applied_from;
  if (params.applied_to) query.applied_to = params.applied_to;

  const response = await apiClient.get<JobApplicationListResponse>("/applications", {
    params: query,
  });
  return response.data;
}

export async function checkDuplicateApplications(params: {
  company_id?: string | null;
  company_name?: string | null;
  job_title?: string | null;
  job_url?: string | null;
  exclude_application_id?: string | null;
}): Promise<DuplicateCheckResponse> {
  const query: Record<string, string> = {};
  if (params.company_id) query.company_id = params.company_id;
  if (params.company_name?.trim()) query.company_name = params.company_name.trim();
  if (params.job_title?.trim()) query.job_title = params.job_title.trim();
  if (params.job_url?.trim()) query.job_url = params.job_url.trim();
  if (params.exclude_application_id) {
    query.exclude_application_id = params.exclude_application_id;
  }

  const response = await apiClient.get<DuplicateCheckResponse>("/applications/duplicates", {
    params: query,
  });
  return response.data;
}

export async function getApplicationDetail(
  applicationId: string,
): Promise<JobApplicationDetail> {
  const response = await apiClient.get<JobApplicationDetail>(
    `/applications/${applicationId}`,
  );
  return response.data;
}

export async function createApplication(
  payload: CreateApplicationPayload,
): Promise<JobApplication> {
  const response = await apiClient.post<JobApplication>("/applications", payload);
  return response.data;
}

export async function updateApplication(
  applicationId: string,
  payload: UpdateApplicationPayload,
): Promise<JobApplicationDetail> {
  const response = await apiClient.patch<JobApplicationDetail>(
    `/applications/${applicationId}`,
    payload,
  );
  return response.data;
}

export async function deleteApplication(applicationId: string): Promise<void> {
  await apiClient.delete(`/applications/${applicationId}`);
}
