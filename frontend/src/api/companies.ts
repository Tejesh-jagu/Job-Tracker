import { apiClient } from "@/api/client";

export interface CompanySummary {
  id: string;
  name: string;
  website_url: string | null;
  careers_url: string | null;
  location: string | null;
  industry: string | null;
}

export interface Company extends CompanySummary {
  notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface CompanyCreatePayload {
  name: string;
  website_url?: string | null;
  careers_url?: string | null;
  location?: string | null;
  industry?: string | null;
  notes?: string | null;
}

export type CompanyUpdatePayload = Partial<CompanyCreatePayload>;

export async function listCompanies(search?: string): Promise<Company[]> {
  const response = await apiClient.get<Company[]>("/companies", {
    params: search?.trim() ? { q: search.trim() } : undefined,
  });
  return response.data;
}

export async function createCompany(payload: CompanyCreatePayload): Promise<Company> {
  const response = await apiClient.post<Company>("/companies", payload);
  return response.data;
}

export async function updateCompany(
  companyId: string,
  payload: CompanyUpdatePayload,
): Promise<Company> {
  const response = await apiClient.patch<Company>(`/companies/${companyId}`, payload);
  return response.data;
}

export async function deleteCompany(companyId: string): Promise<void> {
  await apiClient.delete(`/companies/${companyId}`);
}

