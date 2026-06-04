import type { DashboardSummary, Facility, Reading } from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000/api";

async function getJson<T>(path: string): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`);
  if (!response.ok) {
    throw new Error(`Request failed with ${response.status}`);
  }
  return response.json() as Promise<T>;
}

export function fetchFacilities(): Promise<Facility[]> {
  return getJson<Facility[]>("/facilities/");
}

export function fetchDashboardSummary(facilityId?: number): Promise<DashboardSummary> {
  const params = facilityId ? `?facility=${facilityId}` : "";
  return getJson<DashboardSummary>(`/dashboard/summary/${params}`);
}

export function fetchMetricTrend(facilityId: number, metric: string, start?: Date): Promise<Reading[]> {
  const params = new URLSearchParams({
    facility: String(facilityId),
    metric,
    limit: "500",
  });
  if (start) {
    params.set("start", start.toISOString());
  }
  return getJson<Reading[]>(`/readings/?${params.toString()}`);
}
