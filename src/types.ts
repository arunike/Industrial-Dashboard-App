export type FacilityStatus = "operational" | "warning" | "critical" | "offline";
export type AssetStatus = "running" | "idle" | "maintenance" | "fault" | "offline";
export type DataSource = "mock" | "real_public";

export interface Asset {
  id: number;
  facility: number;
  name: string;
  asset_type: string;
  status: AssetStatus;
  manufacturer: string;
  installed_at: string | null;
}

export interface Facility {
  id: number;
  name: string;
  code: string;
  location: string;
  status: FacilityStatus;
  data_source: DataSource;
  assets?: Asset[];
  asset_count?: number;
}

export interface Reading {
  id?: number;
  facility?: number;
  facility_name?: string;
  asset?: number;
  asset_name?: string;
  metric_name?: string;
  value: number;
  unit: string;
  timestamp: string;
  quality?: string;
}

export interface LatestMetric {
  asset_id: number;
  asset_name: string;
  value: number;
  unit: string;
  timestamp: string;
}

export interface AggregateMetric {
  value: number;
  unit: string;
  metric_name: string;
}

export interface DashboardSummary {
  facility: Facility & { assets: Asset[] };
  asset_counts: Record<AssetStatus, number>;
  latest_metrics: Record<string, Record<string, LatestMetric>>;
  aggregates: Record<string, AggregateMetric>;
  power_trend: Reading[];
  generated_at: string;
}
