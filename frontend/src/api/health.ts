import { apiClient } from "@/api/client";

export interface ApiHealthResponse {
  status: "ok";
  service: string;
  version: string;
  environment: string;
}

export interface DatabaseHealthResponse {
  status: "ok" | "degraded";
  service: string;
  version: string;
  environment: string;
  database: "connected" | "disconnected";
}

export async function getApiHealth(): Promise<ApiHealthResponse> {
  const response = await apiClient.get<ApiHealthResponse>("/health");
  return response.data;
}

export async function getDatabaseHealth(): Promise<DatabaseHealthResponse> {
  const response = await apiClient.get<DatabaseHealthResponse>("/health/db");
  return response.data;
}

