import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  AlertTriangle,
  Bolt,
  Factory,
  Gauge,
  RefreshCw,
  TrendingUp,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { fetchDashboardSummary, fetchFacilities, fetchMetricTrend } from "./api";
import type { DashboardSummary, Facility, Reading } from "./types";

const POLL_INTERVAL_MS = 10000;

const metricLabels: Record<string, string> = {
  total_output_rate: "Total output",
  total_power_consumption: "Power draw",
  average_temperature: "Avg temperature",
  average_uptime: "Avg uptime",
  average_humidity: "Avg humidity",
  average_pm1: "Avg PM1",
  average_pm25: "Avg PM2.5",
  average_pm10: "Avg PM10",
  average_o3: "Avg ozone",
  average_no2: "Avg NO2",
  average_no: "Avg NO",
  average_so2: "Avg SO2",
  average_co: "Avg CO",
};

const metricPreference = [
  "power_consumption",
  "pm25",
  "pm10",
  "o3",
  "no2",
  "no",
  "so2",
  "co",
  "temperature",
  "humidity",
  "relativehumidity",
  "output_rate",
];

const statusCopy: Record<string, string> = {
  operational: "Operational",
  warning: "Warning",
  critical: "Critical",
  offline: "Offline",
  running: "Running",
  idle: "Idle",
  maintenance: "Maintenance",
  fault: "Fault",
};

const sourceCopy: Record<string, string> = {
  mock: "Mock",
  real_public: "Real public data",
};

function formatNumber(value?: number) {
  if (typeof value !== "number") return "0";
  const abs = Math.abs(value);
  const maximumFractionDigits = abs > 0 && abs < 1 ? 3 : 1;
  return new Intl.NumberFormat("en-US", { maximumFractionDigits }).format(value);
}

function formatTime(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    hour: "numeric",
    minute: "2-digit",
  }).format(new Date(value));
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat("en-US", {
    month: "short",
    day: "numeric",
    year: "2-digit",
  }).format(new Date(value));
}

function roundChartValue(value: number) {
  const abs = Math.abs(value);
  return Number(value.toFixed(abs > 0 && abs < 1 ? 3 : 1));
}

function App() {
  const [facilities, setFacilities] = useState<Facility[]>([]);
  const [selectedFacilityId, setSelectedFacilityId] = useState<number | undefined>();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [trend, setTrend] = useState<Reading[]>([]);
  const [trendWindowLabel, setTrendWindowLabel] = useState("Past 2 hours");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  useEffect(() => {
    let cancelled = false;
    fetchFacilities()
      .then((items) => {
        if (cancelled) return;
        setFacilities(items);
        setSelectedFacilityId((current) => current ?? items[0]?.id);
      })
      .catch((err: Error) => setError(err.message));
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedFacilityId) return;
    const facilityId = selectedFacilityId;
    let cancelled = false;

    async function loadDashboard() {
      try {
        setError(null);
        const nextSummary = await fetchDashboardSummary(facilityId);
        const trendMetric = pickTrendMetric(nextSummary);
        const { readings: nextTrend, label } = await fetchTrendWithFallback(facilityId, trendMetric);
        if (cancelled) return;
        setSummary(nextSummary);
        setTrend(nextTrend.slice().reverse());
        setTrendWindowLabel(label);
        setLastUpdated(new Date());
      } catch (err) {
        if (!cancelled) setError(err instanceof Error ? err.message : "Dashboard request failed");
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    setLoading((current) => current || !summary);
    loadDashboard();
    const timer = window.setInterval(loadDashboard, POLL_INTERVAL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
  }, [selectedFacilityId]);

  const chartData = useMemo(() => {
    return trend.map((reading) => ({
      time: trendWindowLabel === "All imported history" ? formatDate(reading.timestamp) : formatTime(reading.timestamp),
      value: roundChartValue(reading.value),
      asset: reading.asset_name,
    }));
  }, [trend, trendWindowLabel]);

  const assets = summary?.facility.assets ?? [];
  const aggregates = summary?.aggregates ?? {};
  const trendMetricName = summary ? pickTrendMetric(summary) : "power_consumption";
  const metricCards = buildMetricCards(aggregates);

  return (
    <main className="dashboard-shell">
      <section className="topbar">
        <div>
          <div className="eyebrow">
            <Factory size={16} />
            Live plant telemetry
          </div>
          <h1>Industrial Operations Dashboard</h1>
        </div>

        <div className="controls">
          <label>
            Facility
            <select
              value={selectedFacilityId ?? ""}
              onChange={(event) => setSelectedFacilityId(Number(event.target.value))}
            >
              {facilities.map((facility) => (
                <option key={facility.id} value={facility.id}>
                  {facility.code} - {facility.name}
                  {facility.data_source === "mock" ? " (Mock)" : ""}
                </option>
              ))}
            </select>
          </label>
          <div className="refresh-chip" title="Dashboard refreshes every 10 seconds">
            <RefreshCw size={15} />
            {lastUpdated ? formatTime(lastUpdated.toISOString()) : "Waiting"}
          </div>
        </div>
      </section>

      {error ? (
        <section className="error-panel">
          <AlertTriangle size={22} />
          <div>
            <strong>API connection issue</strong>
            <span>{error}. Start Django on port 8000 and confirm seed data exists.</span>
          </div>
        </section>
      ) : null}

      {loading ? <DashboardSkeleton /> : null}

      {!loading && summary ? (
        <>
          <section className="plant-strip">
            <div>
              <span className="label">Plant</span>
              <strong>{summary.facility.name}</strong>
              <small>
                {summary.facility.code} / {summary.facility.location}
              </small>
            </div>
            <div className={`status-badge status-${summary.facility.status}`}>
              {statusCopy[summary.facility.status]}
            </div>
            <div className={`source-badge source-${summary.facility.data_source}`}>
              {sourceCopy[summary.facility.data_source]}
            </div>
            <div className="asset-statuses">
              {Object.entries(summary.asset_counts).map(([status, count]) => (
                <span key={status}>
                  {statusCopy[status]} <strong>{count}</strong>
                </span>
              ))}
            </div>
          </section>

          <section className="metric-grid">
            {metricCards.map(({ key, icon: Icon, fallbackUnit }) => {
              const metric = aggregates[key];
              return (
                <article key={key} className="metric-card">
                  <div className="metric-icon">
                    <Icon size={21} />
                  </div>
                  <span>{metricLabels[key] ?? key.replace(/_/g, " ")}</span>
                  <strong>{formatNumber(metric?.value)}</strong>
                  <small>{metric?.unit ?? fallbackUnit}</small>
                </article>
              );
            })}
          </section>

          <section className="main-grid">
            <article className="chart-panel">
              <div className="panel-heading">
                <div>
                  <span className="label">{trendWindowLabel}</span>
                  <h2>{metricDisplayName(trendMetricName)} trend</h2>
                </div>
                <span className="live-indicator">Live</span>
              </div>
              {chartData.length ? (
                <ResponsiveContainer width="100%" height={330}>
                  <AreaChart data={chartData} margin={{ top: 12, right: 12, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="powerGradient" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#0f766e" stopOpacity={0.36} />
                        <stop offset="95%" stopColor="#0f766e" stopOpacity={0.02} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid stroke="#d9e2df" strokeDasharray="3 8" />
                    <XAxis dataKey="time" tickLine={false} axisLine={false} minTickGap={28} />
                    <YAxis tickLine={false} axisLine={false} width={44} />
                    <Tooltip
                      contentStyle={{
                        border: "1px solid #cbd8d5",
                        borderRadius: 8,
                        boxShadow: "0 18px 45px rgba(15, 23, 42, 0.12)",
                      }}
                    />
                    <Area
                      type="monotone"
                      dataKey="value"
                      name="Power"
                      unit={trend[0]?.unit ? ` ${trend[0].unit}` : ""}
                      stroke="#0f766e"
                      strokeWidth={3}
                      fill="url(#powerGradient)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              ) : (
                <EmptyState text={`No ${metricDisplayName(trendMetricName)} trend readings are available for this facility.`} />
              )}
            </article>

            <aside className="asset-panel">
              <div className="panel-heading">
                <div>
                  <span className="label">Assets</span>
                  <h2>Current line state</h2>
                </div>
              </div>
              <div className="asset-list">
                {assets.map((asset) => {
                  const output = summary.latest_metrics.output_rate?.[String(asset.id)];
                  const power = summary.latest_metrics.power_consumption?.[String(asset.id)];
                  const environmental = firstAvailableMetric(summary, asset.id);
                  const isRealPublic = summary.facility.data_source === "real_public";
                  return (
                    <article key={asset.id} className="asset-row">
                      <div>
                        <strong>{asset.name}</strong>
                        <span>{asset.manufacturer || asset.asset_type.replace(/_/g, " ")}</span>
                      </div>
                      <div className="asset-values">
                        {!isRealPublic ? (
                          <span>{output ? `${formatNumber(output.value)} ${output.unit}` : "No output"}</span>
                        ) : null}
                        <span>
                          {power
                            ? `${formatNumber(power.value)} ${power.unit}`
                            : environmental
                              ? `${formatNumber(environmental.value)} ${environmental.unit}`
                              : "No reading"}
                        </span>
                      </div>
                      <div className={`status-dot status-${asset.status}`} title={statusCopy[asset.status]} />
                    </article>
                  );
                })}
              </div>
            </aside>
          </section>
        </>
      ) : null}
    </main>
  );
}

function DashboardSkeleton() {
  return (
    <section className="skeleton-grid" aria-label="Loading dashboard">
      {Array.from({ length: 8 }).map((_, index) => (
        <div className="skeleton" key={index} />
      ))}
    </section>
  );
}

function EmptyState({ text }: { text: string }) {
  return <div className="empty-state">{text}</div>;
}

function buildMetricCards(aggregates: DashboardSummary["aggregates"]) {
  const preferred = [
    { key: "total_output_rate", icon: TrendingUp, fallbackUnit: "units/hr" },
    { key: "total_power_consumption", icon: Bolt, fallbackUnit: "kW" },
    { key: "average_pm25", icon: Gauge, fallbackUnit: "µg/m³" },
    { key: "average_pm10", icon: Gauge, fallbackUnit: "µg/m³" },
    { key: "average_o3", icon: Gauge, fallbackUnit: "ppm" },
    { key: "average_co", icon: Gauge, fallbackUnit: "ppm" },
    { key: "average_no", icon: Gauge, fallbackUnit: "ppm" },
    { key: "average_so2", icon: Gauge, fallbackUnit: "ppm" },
    { key: "average_no2", icon: Gauge, fallbackUnit: "ppm" },
    { key: "average_temperature", icon: Gauge, fallbackUnit: "C" },
    { key: "average_humidity", icon: Activity, fallbackUnit: "%" },
    { key: "average_uptime", icon: Activity, fallbackUnit: "%" },
  ];
  const available = preferred.filter((card) => aggregates[card.key]);
  const cards = available.length ? available : preferred.slice(0, 4);
  return cards.slice(0, 8);
}

function pickTrendMetric(summary: DashboardSummary) {
  const availableMetrics = new Set(Object.values(summary.aggregates).map((metric) => metric.metric_name));
  return metricPreference.find((metric) => availableMetrics.has(metric)) ?? "power_consumption";
}

function metricDisplayName(metricName: string) {
  const aggregateKey = Object.entries(metricLabels).find(([key]) => key.endsWith(metricName))?.[0];
  return aggregateKey ? metricLabels[aggregateKey] : metricName.replace(/_/g, " ");
}

function firstAvailableMetric(summary: DashboardSummary, assetId: number) {
  for (const metric of metricPreference) {
    const reading = summary.latest_metrics[metric]?.[String(assetId)];
    if (reading) return reading;
  }
  return undefined;
}

async function fetchTrendWithFallback(facilityId: number, metric: string) {
  const windows = [
    { label: "Past 2 hours", start: new Date(Date.now() - 2 * 60 * 60 * 1000) },
    { label: "Past 30 days", start: new Date(Date.now() - 30 * 24 * 60 * 60 * 1000) },
    { label: "All imported history", start: undefined },
  ];

  for (const window of windows) {
    const readings = await fetchMetricTrend(facilityId, metric, window.start);
    if (readings.length > 0) {
      return { readings, label: window.label };
    }
  }

  return { readings: [], label: "All imported history" };
}

export default App;
