import axios, { AxiosError, type InternalAxiosRequestConfig } from "axios";

const apiBaseUrl = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
const CSRF_COOKIE_NAME = "jobtrack_csrf";
const CSRF_HEADER_NAME = "X-CSRF-Token";
const MUTATING_METHODS = new Set(["post", "put", "patch", "delete"]);

let inMemoryCsrfToken: string | null = null;

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token;
}

export function getCsrfTokenFromCookie(): string | null {
  if (typeof document === "undefined") {
    return null;
  }
  const cookies = document.cookie ? document.cookie.split("; ") : [];
  for (const cookie of cookies) {
    const separatorIndex = cookie.indexOf("=");
    if (separatorIndex === -1) continue;
    const name = cookie.slice(0, separatorIndex);
    if (name === CSRF_COOKIE_NAME) {
      return decodeURIComponent(cookie.slice(separatorIndex + 1));
    }
  }
  return null;
}

export function getActiveCsrfToken(): string | null {
  return getCsrfTokenFromCookie() || inMemoryCsrfToken;
}

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10000,
  withCredentials: true,
  headers: {
    "Content-Type": "application/json",
    Accept: "application/json",
  },
});

async function ensureCsrfToken(): Promise<string | null> {
  const existing = getActiveCsrfToken();
  if (existing) {
    return existing;
  }

  const response = await apiClient.get<{ csrf_token: string }>("/auth/csrf");
  const token = response.data?.csrf_token ?? getCsrfTokenFromCookie();
  if (token) {
    setCsrfToken(token);
  }
  return token;
}

apiClient.interceptors.request.use(
  async (config: InternalAxiosRequestConfig) => {
    const method = (config.method ?? "get").toLowerCase();
    if (MUTATING_METHODS.has(method)) {
      const token = await ensureCsrfToken();
      if (token) {
        config.headers.set(CSRF_HEADER_NAME, token);
      }
    }
    return config;
  },
);

type ValidationErrorItem = {
  loc?: Array<string | number>;
  msg?: string;
};

type FastApiErrorBody = {
  detail?: string | ValidationErrorItem[];
};

export function extractApiErrorMessage(
  error: unknown,
  fallback = "Something went wrong. Please try again.",
): string {
  if (error instanceof AxiosError) {
    if (!error.response) {
      return "Unable to connect to the server. Please verify the backend is running.";
    }
    const data = error.response.data as FastApiErrorBody | undefined;
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
    if (Array.isArray(data?.detail) && data.detail.length > 0) {
      const first = data.detail[0];
      if (first?.msg) {
        return first.msg.replace(/^Value error,\s*/i, "");
      }
    }
  }
  if (error instanceof Error && error.message) {
    return error.message;
  }
  return fallback;
}
