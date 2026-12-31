export interface Persona {
  rep_code: string;
  name: string;
  specialization: string;
  bio: string | null;
  assigned_customers: number;
}

export interface Me {
  session_id: string;
  role: string;
  rep_code: string;
  rep_name: string;
  specialization: string;
  is_demo: boolean;
  dataset_label: string;
}

export interface Paginated<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(err.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  listPersonas: () => apiFetch<Persona[]>("/api/v1/demo/personas"),
  selectPersona: (rep_code: string) =>
    apiFetch<Me>("/api/v1/demo/session", {
      method: "POST",
      body: JSON.stringify({ rep_code }),
    }),
  getMe: () => apiFetch<Me>("/api/v1/me"),
  getDashboard: (industry?: string) => {
    const q = industry ? `?industry=${encodeURIComponent(industry)}` : "";
    return apiFetch<Record<string, any>>(`/api/v1/dashboard${q}`);
  },
  listCustomers: (params: { search?: string; industry?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    if (params.industry) qs.set("industry", params.industry);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return apiFetch<Paginated<Record<string, any>>>(`/api/v1/customers?${qs.toString()}`);
  },
  getCustomer: (id: number) => apiFetch<Record<string, any>>(`/api/v1/customers/${id}`),
  listReorders: (params: {
    contact_status?: string;
    industry?: string;
    search?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.contact_status) qs.set("contact_status", params.contact_status);
    if (params.industry) qs.set("industry", params.industry);
    if (params.search) qs.set("search", params.search);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return apiFetch<Paginated<Record<string, any>>>(`/api/v1/reorders?${qs.toString()}`);
  },
  listActions: (params: {
    status?: string;
    priority_tier?: string;
    search?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.status) qs.set("status", params.status);
    if (params.priority_tier) qs.set("priority_tier", params.priority_tier);
    if (params.search) qs.set("search", params.search);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return apiFetch<Paginated<Record<string, any>>>(`/api/v1/actions?${qs.toString()}`);
  },
  updateActionStatus: (action_code: string, status: string, note?: string) =>
    apiFetch<{ action_code: string; status: string; isolated_demo_session: boolean }>(
      `/api/v1/actions/${encodeURIComponent(action_code)}/status`,
      { method: "POST", body: JSON.stringify({ status, note }) }
    ),
  listAnomalies: (params: { direction?: string; severity?: string; search?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params.direction) qs.set("direction", params.direction);
    if (params.severity) qs.set("severity", params.severity);
    if (params.search) qs.set("search", params.search);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return apiFetch<Paginated<Record<string, any>>>(`/api/v1/anomalies?${qs.toString()}`);
  },
  getRecommendations: (params: { search?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params.search) qs.set("search", params.search);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return apiFetch<Record<string, any>>(`/api/v1/recommendations?${qs.toString()}`);
  },
  listInactivity: (params: { risk_tier?: string; page?: number; page_size?: number }) => {
    const qs = new URLSearchParams();
    if (params.risk_tier) qs.set("risk_tier", params.risk_tier);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 25));
    return apiFetch<Paginated<Record<string, any>>>(`/api/v1/inactivity?${qs.toString()}`);
  },
  getModels: () => apiFetch<Record<string, any>>("/api/v1/models"),
  getBenchmark: () => apiFetch<Record<string, any>>("/api/v1/benchmark"),
  listSignals: (params: { signal_type?: string; tier?: string; small_only?: boolean; search?: string }) => {
    const qs = new URLSearchParams();
    if (params.signal_type) qs.set("signal_type", params.signal_type);
    if (params.tier) qs.set("tier", params.tier);
    if (params.small_only) qs.set("small_only", "true");
    if (params.search) qs.set("search", params.search);
    return apiFetch<Record<string, any>>(`/api/v1/signals?${qs.toString()}`);
  },
  searchNihGrants: (q: string, min_amount = 100000, limit = 8) => {
    const qs = new URLSearchParams({ q, min_amount: String(min_amount), limit: String(limit) });
    return apiFetch<Record<string, any>>(`/api/v1/signals/nih?${qs.toString()}`);
  },
};

export function fmtUSD(val: number | null | undefined): string {
  if (val === null || val === undefined || Number.isNaN(val)) return "—";
  return new Intl.NumberFormat("en-US", {
    style: "currency",
    currency: "USD",
    maximumFractionDigits: 0,
  }).format(val);
}
