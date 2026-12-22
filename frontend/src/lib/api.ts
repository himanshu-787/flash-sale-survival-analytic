import type {
  AlertItem,
  AnalyticsPayload,
  OverviewMetrics,
  ProductInventory,
  SimStatus,
  TrafficWindow,
} from "./types";

const API_BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function getJson<T>(path: string, timeoutMs = 2500): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const res = await fetch(`${API_BASE}${path}`, { signal: controller.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return (await res.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}

async function postJson<T>(path: string, body?: unknown): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as T;
}

export const api = {
  baseUrl: API_BASE,
  health: () => getJson<{ status: string; pipeline_mode: string; database_backend: string }>("/health"),
  metrics: () => getJson<OverviewMetrics>("/metrics"),
  traffic: (limit = 30) => getJson<{ windows: TrafficWindow[] }>(`/traffic?limit=${limit}`),
  inventory: () => getJson<{ items: ProductInventory[] }>("/inventory"),
  alerts: (limit = 30) => getJson<{ alerts: AlertItem[] }>(`/alerts?limit=${limit}`),
  analytics: () => getJson<AnalyticsPayload>("/analytics"),
  simStatus: () => getJson<SimStatus>("/simulate/status"),
  simStart: (scenario: string, rate_eps?: number) =>
    postJson<SimStatus>("/simulate/start", { scenario, rate_eps, window_seconds: 3 }),
  simStop: () => postJson<SimStatus>("/simulate/stop"),
  simBatch: (scenario: string, windows = 2) =>
    postJson("/simulate/batch", { scenario, windows }),
  simReset: () => postJson<SimStatus>("/simulate/reset"),
};
