export interface OverviewMetrics {
  total_events: number;
  active_users: number;
  total_orders: number;
  paid_orders: number;
  successful_payments: number;
  failed_payments: number;
  revenue: number;
  conversion_rate_pct: number;
  payment_success_pct: number;
  cart_abandonment_pct: number;
  avg_order_value: number;
  active_alerts: number;
  current_eps: number;
  current_p95_latency_ms: number;
  current_error_rate_pct: number;
  current_z_score: number;
  health_status: "HEALTHY" | "DEGRADED" | "CRITICAL" | string;
  pipeline_mode: string;
}

export interface TrafficWindow {
  window_start: string;
  window_end: string;
  scenario: string;
  total_events: number;
  events_per_second: number;
  active_users: number;
  orders_created: number;
  orders_per_minute: number;
  payments_success: number;
  payments_failed: number;
  payment_success_pct: number;
  conversion_rate_pct: number;
  abandonment_pct: number;
  avg_order_value: number;
  revenue: number;
  avg_latency_ms: number;
  p95_latency_ms: number;
  p99_latency_ms: number;
  error_rate_pct: number;
  z_score: number;
  health_status: string;
  processing_ms: number;
}

export interface ProductInventory {
  product_id: string;
  name: string;
  category: string;
  base_price: number;
  flash_price: number;
  initial_stock: number;
  current_stock: number;
  units_sold: number;
  depletion_rate: number;
  sell_through_pct: number;
  revenue: number;
  is_hot_sku: boolean;
  status: string;
}

export interface AlertItem {
  alert_id: string;
  alert_time: string;
  alert_type: string;
  severity: "INFO" | "WARNING" | "CRITICAL" | string;
  product_id?: string | null;
  metric_value: number;
  threshold_value: number;
  message: string;
  resolved: boolean;
}

export interface FunnelStage {
  stage: string;
  event_type: string;
  count: number;
}

export interface AnalyticsPayload {
  funnel: FunnelStage[];
  checkout_abandonments: number;
  payment_failure_reasons: { reason: string; count: number }[];
  top_products: ProductInventory[];
  all_products: ProductInventory[];
}

export interface ScenarioSpec {
  name: string;
  label: string;
  description: string;
  default_eps: number;
}

export interface SimStatus {
  running: boolean;
  active_scenario: string;
  rate_eps: number;
  windows_processed: number;
  total_events_emitted: number;
  duplicates_dropped: number;
  late_events_dropped: number;
  pipeline_mode: string;
  kafka_configured: boolean;
  available_scenarios: ScenarioSpec[];
}
