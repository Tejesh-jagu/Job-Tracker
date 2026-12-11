import { apiClient, setCsrfToken } from "@/api/client";

export interface User {
  id: string;
  full_name: string;
  email: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthSessionResponse {
  user: User;
  csrf_token: string;
}

export interface RegisterPayload {
  full_name: string;
  email: string;
  password: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export async function initCsrf(): Promise<string> {
  const response = await apiClient.get<{ csrf_token: string }>("/auth/csrf");
  setCsrfToken(response.data.csrf_token);
  return response.data.csrf_token;
}

export async function registerUser(payload: RegisterPayload): Promise<AuthSessionResponse> {
  const response = await apiClient.post<AuthSessionResponse>("/auth/register", payload);
  setCsrfToken(response.data.csrf_token);
  return response.data;
}

export async function loginUser(payload: LoginPayload): Promise<AuthSessionResponse> {
  const response = await apiClient.post<AuthSessionResponse>("/auth/login", payload);
  setCsrfToken(response.data.csrf_token);
  return response.data;
}

export async function logoutUser(): Promise<void> {
  try {
    await apiClient.post("/auth/logout");
  } finally {
    setCsrfToken(null);
  }
}

export async function getCurrentUser(): Promise<AuthSessionResponse> {
  const response = await apiClient.get<AuthSessionResponse>("/auth/me");
  setCsrfToken(response.data.csrf_token);
  return response.data;
}

