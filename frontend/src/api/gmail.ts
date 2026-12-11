import { apiClient } from "@/api/client";
import type { ApplicationStatus } from "@/api/applications";

export interface GmailStatusResponse {
  oauth_configured: boolean;
  connected: boolean;
  gmail_email: string | null;
  scopes: string[];
  status: string;
  last_synced_at: string | null;
  next_sync_at: string | null;
  last_sync_error: string | null;
  pending_suggestions_count: number;
  total_synced_emails: number;
}

export interface GmailConnectResponse {
  authorization_url: string;
}

export interface GmailSyncResponse {
  fetched_messages: number;
  skipped_duplicates: number;
  recruitment_detected: number;
  suggestions_created: number;
  last_synced_at: string;
}

export interface MatchedApplicationPreview {
  id: string;
  job_title: string;
  status: ApplicationStatus;
  company_name: string;
}

export type ReviewStatus = "pending" | "confirmed" | "dismissed" | "ignored";

export interface GmailSuggestionItem {
  id: string;
  gmail_message_id: string;
  sender: string;
  subject: string;
  snippet: string | null;
  body_preview: string | null;
  received_at: string;
  classification: string | null;
  suggested_status: ApplicationStatus | null;
  matched_company_id: string | null;
  matched_company_name: string | null;
  matched_application_id: string | null;
  matched_application: MatchedApplicationPreview | null;
  match_confidence: string | null;
  match_reason: string | null;
  review_status: ReviewStatus;
  reviewed_at: string | null;
}

export interface GmailDisconnectResponse {
  message: string;
  deleted_emails_count: number;
}

export async function getGmailStatus(): Promise<GmailStatusResponse> {
  const response = await apiClient.get<GmailStatusResponse>("/gmail/status");
  return response.data;
}

export async function connectGmail(): Promise<GmailConnectResponse> {
  const response = await apiClient.post<GmailConnectResponse>("/gmail/connect");
  return response.data;
}

export async function syncGmail(): Promise<GmailSyncResponse> {
  const response = await apiClient.post<GmailSyncResponse>("/gmail/sync");
  return response.data;
}

export async function listGmailSuggestions(
  reviewStatus: "pending" | "confirmed" | "dismissed" | "all" = "pending",
): Promise<GmailSuggestionItem[]> {
  const response = await apiClient.get<GmailSuggestionItem[]>("/gmail/suggestions", {
    params: { review_status: reviewStatus },
  });
  return response.data;
}

export async function confirmGmailSuggestion(
  emailId: string,
  payload: {
    application_id?: string | null;
    status?: ApplicationStatus | null;
    note?: string | null;
  },
): Promise<GmailSuggestionItem> {
  const response = await apiClient.post<GmailSuggestionItem>(
    `/gmail/suggestions/${emailId}/confirm`,
    payload,
  );
  return response.data;
}

export async function dismissGmailSuggestion(
  emailId: string,
): Promise<GmailSuggestionItem> {
  const response = await apiClient.post<GmailSuggestionItem>(
    `/gmail/suggestions/${emailId}/dismiss`,
  );
  return response.data;
}

export async function disconnectGmail(): Promise<GmailDisconnectResponse> {
  const response = await apiClient.post<GmailDisconnectResponse>("/gmail/disconnect");
  return response.data;
}

