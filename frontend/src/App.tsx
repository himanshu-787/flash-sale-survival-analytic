import React, { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Database,
  ExternalLink,
  Gauge,
  Package,
  Play,
  RefreshCw,
  RotateCcw,
  ShoppingCart,
  Square,
  TrendingUp,
  Users,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { api } from "./lib/api";
import {
  FALLBACK_ALERTS,
  FALLBACK_ANALYTICS,
  FALLBACK_METRICS,
  FALLBACK_PRODUCTS,
  FALLBACK_SIM_STATUS,
  FALLBACK_WINDOWS,
} from "./lib/fallbackData";
import type {
  AlertItem,
  AnalyticsPayload,
  OverviewMetrics,
  ProductInventory,
  SimStatus,
  TrafficWindow,
} from "./lib/types";

const formatINR = (val: number) =>
  new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(val);

const formatTime = (iso: string) => {
  if (!iso.includes("T")) return iso;
  return iso.split("T")[1].slice(0, 8);
};

const HEALTH_STYLE: Record<string, string> = {
  HEALTHY: "bg-emerald-500/15 text-emerald-300 border-emerald-500/40",
  DEGRADED: "bg-amber-500/15 text-amber-300 border-amber-500/40",
  CRITICAL: "bg-rose-500/15 text-rose-300 border-rose-500/40",
};

const SEVERITY_STYLE: Record<string, string> = {
  CRITICAL: "bg-rose-500/15 text-rose-300 border-rose-500/30",
  WARNING: "bg-amber-500/15 text-amber-300 border-amber-500/30",
  INFO: "bg-sky-500/15 text-sky-300 border-sky-500/30",
};

const STOCK_BAR_COLORS: Record<string, string> = {
  HEALTHY: "bg-emerald-500",
  LOW: "bg-amber-400",
  CRITICAL: "bg-orange-500",
  DEPLETED: "bg-rose-600",
};

const FUNNEL_COLORS = ["#38bdf8", "#60a5fa", "#818cf8", "#a78bfa", "#34d399"];

export default function App() {
  const [liveMode, setLiveMode] = useState(false);
  const [dbBackend, setDbBackend] = useState("snapshot");
  const [metrics, setMetrics] = useState<OverviewMetrics>(FALLBACK_METRICS);
  const [windows, setWindows] = useState<TrafficWindow[]>(FALLBACK_WINDOWS);
  const [inventory, setInventory] = useState<ProductInventory[]>(FALLBACK_PRODUCTS);
  const [alerts, setAlerts] = useState<AlertItem[]>(FALLBACK_ALERTS);
  const [analytics, setAnalytics] = useState<AnalyticsPayload>(FALLBACK_ANALYTICS);
  const [simStatus, setSimStatus] = useState<SimStatus>(FALLBACK_SIM_STATUS);
  const [selectedScenario, setSelectedScenario] = useState("heavy_flash_sale");
  const [busy, setBusy] = useState(false);
  const [activeTab, setActiveTab] = useState<"overview" | "analytics" | "inventory" | "alerts">("overview");

  const refresh = useCallback(async () => {
    try {
      const h = await api.health();
      const [m, t, inv, al, an, ss] = await Promise.all([
        api.metrics(),
        api.traffic(30),
        api.inventory(),
        api.alerts(25),
        api.analytics(),
        api.simStatus(),
      ]);
      setLiveMode(true);
      setDbBackend(h.database_backend);
      setMetrics(m);
      setWindows(t.windows.map((w) => ({ ...w, window_start: formatTime(w.window_start) })));
      setInventory(inv.items);
      setAlerts(al.alerts);
      setAnalytics(an);
      setSimStatus(ss);
    } catch {
      setLiveMode(false);
      setDbBackend("snapshot");
    }
  }, []);

  useEffect(() => {
    refresh();
    const id = setInterval(refresh, 4000);
    return () => clearInterval(id);
  }, [refresh]);

  const handleAction = async (fn: () => Promise<unknown>) => {
    if (!liveMode) return;
    setBusy(true);
    try {
      await fn();
      await refresh();
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      {/* Header */}
      <header className="sticky top-0 z-20 border-b border-slate-800/80 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-500/20 text-indigo-400 border border-indigo-500/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-bold tracking-tight text-white sm:text-lg">
                Flash Sale Survival, Monitoring & Analytics
              </h1>
              <p className="text-xs text-slate-400">
                IIIT Raichur &middot; Big Data Analytics (CS414) &middot; Himanshu Yadav, Hemant Parte, Smaran Reddy
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-medium ${
                liveMode
                  ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
                  : "border-amber-500/40 bg-amber-500/10 text-amber-300"
              }`}
            >
              <Database className="h-3.5 w-3.5" />
              {liveMode ? `LIVE API (${dbBackend})` : "Measured Benchmark Snapshot (Offline Mode)"}
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold ${
                HEALTH_STYLE[metrics.health_status] || HEALTH_STYLE.HEALTHY
              }`}
            >
              <Activity className="h-3.5 w-3.5" />
              {metrics.health_status}
            </span>
            <a
              href="https://github.com/himanshu-787/flash-sale-survival-analytic"
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1 text-xs text-slate-200 hover:border-slate-500"
            >
              GitHub <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="mx-auto flex max-w-7xl gap-1 px-4 pb-2 sm:px-6">
          {[
            { id: "overview", label: "Real-Time Overview", icon: Gauge },
            { id: "analytics", label: "Funnel & Business", icon: BarChart3 },
            { id: "inventory", label: "Inventory Monitor", icon: Package },
            { id: "alerts", label: `Alerts (${alerts.length})`, icon: AlertTriangle },
          ].map((tab) => {
            const Icon = tab.icon;
            const active = activeTab === tab.id;
            return (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id as typeof activeTab)}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                  active
                    ? "bg-indigo-600 text-white shadow"
                    : "text-slate-400 hover:bg-slate-800/70 hover:text-slate-200"
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                {tab.label}
              </button>
            );
          })}
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-5 sm:px-6">
        {/* Scenario Banner & Controls */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-sm font-semibold text-white">Scenario Simulation Controls</h2>
              <p className="text-xs text-slate-400">
                {liveMode
                  ? `Connected to FastAPI (${api.baseUrl}) · Windows processed: ${simStatus.windows_processed} · Duplicates dropped: ${simStatus.duplicates_dropped}`
                  : "Backend offline — displaying genuine measured results from experiments/benchmark.py (152,000 generated events across E1–E6). Start FastAPI locally to enable live controls."}
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <select
                value={selectedScenario}
                onChange={(e) => setSelectedScenario(e.target.value)}
                disabled={!liveMode || busy}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100 disabled:opacity-50"
              >
                {simStatus.available_scenarios.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.label} (~{s.default_eps} EPS)
                  </option>
                ))}
              </select>
              <button
                onClick={() => handleAction(() => api.simBatch(selectedScenario, 2))}
                disabled={!liveMode || busy}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-500 disabled:opacity-40"
              >
                <Zap className="h-3.5 w-3.5" /> Run Burst (+2 win)
              </button>
              {simStatus.running ? (
                <button
                  onClick={() => handleAction(() => api.simStop())}
                  disabled={!liveMode || busy}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-rose-500 disabled:opacity-40"
                >
                  <Square className="h-3.5 w-3.5" /> Stop Stream
                </button>
              ) : (
                <button
                  onClick={() => handleAction(() => api.simStart(selectedScenario))}
                  disabled={!liveMode || busy}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-emerald-500 disabled:opacity-40"
                >
                  <Play className="h-3.5 w-3.5" /> Start Stream
                </button>
              )}
              <button
                onClick={() => handleAction(() => api.simReset())}
                disabled={!liveMode || busy}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 hover:border-slate-500 disabled:opacity-40"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Reset
              </button>
              <button
                onClick={refresh}
                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-xs text-slate-300 hover:border-slate-500"
                title="Refresh"
              >
                <RefreshCw className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        </section>

        {/* KPI Cards */}
        <section className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
          <KpiCard icon={Activity} label="Total Events" value={metrics.total_events.toLocaleString()} sub={`${metrics.current_eps.toFixed(1)} EPS latest`} color="text-sky-400" />
          <KpiCard icon={Users} label="Active Users" value={metrics.active_users.toLocaleString()} sub={`Z-score: ${metrics.current_z_score.toFixed(2)}`} color="text-indigo-400" />
          <KpiCard icon={ShoppingCart} label="Total Orders" value={metrics.total_orders.toLocaleString()} sub={`Conv: ${metrics.conversion_rate_pct.toFixed(1)}%`} color="text-violet-400" />
          <KpiCard icon={CheckCircle2} label="Payment Success" value={`${metrics.payment_success_pct.toFixed(1)}%`} sub={`${metrics.failed_payments.toLocaleString()} failed`} color={metrics.payment_success_pct < 85 ? "text-rose-400" : "text-emerald-400"} />
          <KpiCard icon={TrendingUp} label="Revenue" value={formatINR(metrics.revenue)} sub={`AOV: ${formatINR(metrics.avg_order_value)}`} color="text-emerald-400" />
          <KpiCard icon={Gauge} label="P95 Latency" value={`${metrics.current_p95_latency_ms.toFixed(1)} ms`} sub={`Err: ${metrics.current_error_rate_pct.toFixed(2)}%`} color={metrics.current_p95_latency_ms > 250 ? "text-rose-400" : "text-amber-300"} />
        </section>

        {/* TAB: OVERVIEW */}
        {activeTab === "overview" && (
          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Events Per Second (EPS) & Active Users" subtitle="Windowed ingestion rate across traffic regimes">
              <ResponsiveContainer width="100%" height={250}>
                <AreaChart data={windows}>
                  <defs>
                    <linearGradient id="epsGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="#38bdf8" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="window_start" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Area type="monotone" dataKey="events_per_second" name="EPS" stroke="#38bdf8" fill="url(#epsGrad)" strokeWidth={2} />
                  <Line type="monotone" dataKey="orders_per_minute" name="Orders / min" stroke="#a78bfa" strokeWidth={2} dot={false} />
                </AreaChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title="Response Latency (Avg / P95 / P99 ms)" subtitle="Tail-latency amplification under flash-sale load">
              <ResponsiveContainer width="100%" height={250}>
                <LineChart data={windows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="window_start" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="avg_latency_ms" name="Avg ms" stroke="#34d399" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="p95_latency_ms" name="P95 ms" stroke="#fbbf24" strokeWidth={2} dot={false} />
                  <Line type="monotone" dataKey="p99_latency_ms" name="P99 ms" stroke="#f43f5e" strokeWidth={2} dot={false} />
                </LineChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title="Payment Success vs Failure Trend (%)" subtitle="Detects gateway degradation & outage spikes">
              <ResponsiveContainer width="100%" height={230}>
                <LineChart data={windows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="window_start" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis domain={[0, 100]} tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} />
                  <Legend wrapperStyle={{ fontSize: 12 }} />
                  <Line type="monotone" dataKey="payment_success_pct" name="Payment Success %" stroke="#34d399" strokeWidth={2.2} />
                  <Line type="monotone" dataKey="error_rate_pct" name="Error Rate %" stroke="#f43f5e" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title="Rolling Z-Score Anomaly Index" subtitle="Traffic spike threshold Z >= 2.5">
              <ResponsiveContainer width="100%" height={230}>
                <BarChart data={windows}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="window_start" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} />
                  <Bar dataKey="z_score" name="Z-Score" radius={[4, 4, 0, 0]}>
                    {windows.map((entry, idx) => (
                      <Cell key={idx} fill={entry.z_score >= 4 ? "#f43f5e" : entry.z_score >= 2.5 ? "#fbbf24" : "#38bdf8"} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>
          </div>
        )}

        {/* TAB: ANALYTICS */}
        {activeTab === "analytics" && (
          <div className="grid gap-4 lg:grid-cols-2">
            <ChartCard title="Flash-Sale Conversion Funnel" subtitle={`Checkout abandonments: ${analytics.checkout_abandonments.toLocaleString()}`}>
              <ResponsiveContainer width="100%" height={270}>
                <BarChart data={analytics.funnel} layout="vertical" margin={{ left: 20 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis type="number" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <YAxis dataKey="stage" type="category" width={125} tick={{ fill: "#cbd5e1", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} />
                  <Bar dataKey="count" name="Events" radius={[0, 6, 6, 0]}>
                    {analytics.funnel.map((_, idx) => (
                      <Cell key={idx} fill={FUNNEL_COLORS[idx % FUNNEL_COLORS.length]} />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <ChartCard title="Payment Failure Reasons" subtitle="Breakdown of declined/timed-out attempts">
              <ResponsiveContainer width="100%" height={270}>
                <BarChart data={analytics.payment_failure_reasons}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="reason" tick={{ fill: "#94a3b8", fontSize: 10 }} />
                  <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                  <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} />
                  <Bar dataKey="count" name="Failures" fill="#fb7185" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </ChartCard>

            <div className="lg:col-span-2">
              <ChartCard title="Revenue by Product (INR)" subtitle="Top-performing flash-sale SKUs">
                <ResponsiveContainer width="100%" height={260}>
                  <BarChart data={analytics.all_products}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="product_id" tick={{ fill: "#94a3b8", fontSize: 11 }} />
                    <YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} />
                    <Tooltip contentStyle={{ background: "#0f172a", border: "1px solid #334155", borderRadius: 8 }} formatter={(v: number) => formatINR(v)} />
                    <Bar dataKey="revenue" name="Revenue" fill="#34d399" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </ChartCard>
            </div>
          </div>
        )}

        {/* TAB: INVENTORY */}
        {activeTab === "inventory" && (
          <section className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/70">
            <div className="border-b border-slate-800 px-5 py-3.5">
              <h2 className="text-sm font-semibold text-white">Live SKU Inventory & Depletion Rate</h2>
              <p className="text-xs text-slate-400">Tracks remaining stock, sell-through percentage, and units sold per minute</p>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-950/60 text-slate-400">
                  <tr>
                    <th className="px-4 py-3">SKU</th>
                    <th className="px-4 py-3">Product</th>
                    <th className="px-4 py-3">Flash Price</th>
                    <th className="px-4 py-3">Remaining / Initial</th>
                    <th className="px-4 py-3">Sell-Through</th>
                    <th className="px-4 py-3">Depletion (/min)</th>
                    <th className="px-4 py-3">Revenue</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/70">
                  {inventory.map((item) => {
                    const leftPct = Math.round((item.current_stock / Math.max(item.initial_stock, 1)) * 100);
                    return (
                      <tr key={item.product_id} className="hover:bg-slate-800/40">
                        <td className="px-4 py-3 font-mono text-indigo-300">{item.product_id}</td>
                        <td className="px-4 py-3 font-medium text-white">
                          {item.name}
                          {item.is_hot_sku && (
                            <span className="ml-2 rounded bg-rose-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-rose-300">
                              HOT
                            </span>
                          )}
                        </td>
                        <td className="px-4 py-3 text-slate-300">{formatINR(item.flash_price)}</td>
                        <td className="px-4 py-3">
                          <div className="mb-1 flex justify-between text-[11px] text-slate-300">
                            <span>{item.current_stock} / {item.initial_stock}</span>
                            <span>{leftPct}%</span>
                          </div>
                          <div className="h-1.5 w-28 overflow-hidden rounded-full bg-slate-800">
                            <div
                              className={`h-full ${STOCK_BAR_COLORS[item.status] || "bg-emerald-500"}`}
                              style={{ width: `${leftPct}%` }}
                            />
                          </div>
                        </td>
                        <td className="px-4 py-3 text-slate-200">{item.sell_through_pct.toFixed(1)}%</td>
                        <td className="px-4 py-3 text-slate-200">{item.depletion_rate.toFixed(1)}</td>
                        <td className="px-4 py-3 font-medium text-emerald-300">{formatINR(item.revenue)}</td>
                        <td className="px-4 py-3">
                          <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${SEVERITY_STYLE[item.status === "DEPLETED" || item.status === "CRITICAL" ? "CRITICAL" : item.status === "LOW" ? "WARNING" : "INFO"]}`}>
                            {item.status}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {/* TAB: ALERTS */}
        {activeTab === "alerts" && (
          <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
            <h2 className="mb-3 text-sm font-semibold text-white">Real-Time Anomaly & Threshold Alerts</h2>
            {alerts.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-400">No active alerts detected in the current windows.</p>
            ) : (
              <div className="space-y-2.5">
                {alerts.map((a) => (
                  <div
                    key={a.alert_id}
                    className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5"
                  >
                    <div className="flex items-start gap-3">
                      <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${a.severity === "CRITICAL" ? "text-rose-400" : "text-amber-400"}`} />
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-xs font-semibold text-white">{a.alert_type}</span>
                          <span className={`rounded-full border px-2 py-0.5 text-[10px] font-semibold ${SEVERITY_STYLE[a.severity] || SEVERITY_STYLE.WARNING}`}>
                            {a.severity}
                          </span>
                          {a.product_id && (
                            <span className="rounded bg-slate-800 px-1.5 py-0.5 font-mono text-[10px] text-indigo-300">
                              {a.product_id}
                            </span>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-slate-300">{a.message}</p>
                      </div>
                    </div>
                    <div className="text-right font-mono text-[11px] text-slate-400">
                      <div>val: {a.metric_value} / thr: {a.threshold_value}</div>
                      <div>{formatTime(a.alert_time)}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>
        )}
      </main>

      <footer className="border-t border-slate-800/70 py-4 text-center text-xs text-slate-500">
        Flash Sale Survival, Monitoring & Analytics &middot; IIIT Raichur &middot; CS414 Big Data Analytics &middot; Dr. Vishal Sharma
      </footer>
    </div>
  );
}

function KpiCard({
  icon: Icon,
  label,
  value,
  sub,
  color,
}: {
  icon: React.ElementType;
  label: string;
  value: string;
  sub: string;
  color: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/70 p-3.5">
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-medium text-slate-400">{label}</span>
        <Icon className={`h-4 w-4 ${color}`} />
      </div>
      <div className="mt-2 text-lg font-bold tracking-tight text-white">{value}</div>
      <div className="mt-0.5 text-[11px] text-slate-400">{sub}</div>
    </div>
  );
}

function ChartCard({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <section className="rounded-2xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3">
        <h3 className="text-sm font-semibold text-white">{title}</h3>
        <p className="text-xs text-slate-400">{subtitle}</p>
      </div>
      {children}
    </section>
  );
}
