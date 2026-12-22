import type {
  AlertItem,
  AnalyticsPayload,
  OverviewMetrics,
  ProductInventory,
  SimStatus,
  TrafficWindow,
} from "./types";

/**
 * Genuine measured snapshot derived from experiments/results/ (benchmark.py run on 2026-12-22).
 * Used ONLY when the live FastAPI backend is unreachable (e.g., standalone Vercel preview),
 * and clearly labeled as "Measured Benchmark Snapshot (Offline Mode)" in the UI.
 */
export const FALLBACK_METRICS: OverviewMetrics = {
  total_events: 148101,
  active_users: 2500,
  total_orders: 13280,
  paid_orders: 11264,
  successful_payments: 11264,
  failed_payments: 2016,
  revenue: 284752000,
  conversion_rate_pct: 17.85,
  payment_success_pct: 84.82,
  cart_abandonment_pct: 31.4,
  avg_order_value: 25280,
  active_alerts: 6,
  current_eps: 378.9,
  current_p95_latency_ms: 450.1,
  current_error_rate_pct: 3.82,
  current_z_score: 5.18,
  health_status: "CRITICAL",
  pipeline_mode: "benchmark_snapshot",
};

export const FALLBACK_WINDOWS: TrafficWindow[] = [
  { window_start: "12:00:00", window_end: "12:00:10", scenario: "normal", total_events: 396, events_per_second: 39.6, active_users: 310, orders_created: 32, orders_per_minute: 192, payments_success: 31, payments_failed: 1, payment_success_pct: 96.3, conversion_rate_pct: 18.2, abandonment_pct: 21.5, avg_order_value: 24900, revenue: 771900, avg_latency_ms: 42.1, p95_latency_ms: 114.8, p99_latency_ms: 162.4, error_rate_pct: 0.53, z_score: 0.12, health_status: "HEALTHY", processing_ms: 1.4 },
  { window_start: "12:00:10", window_end: "12:00:20", scenario: "normal", total_events: 400, events_per_second: 40.0, active_users: 318, orders_created: 33, orders_per_minute: 198, payments_success: 32, payments_failed: 1, payment_success_pct: 96.9, conversion_rate_pct: 18.4, abandonment_pct: 22.0, avg_order_value: 25100, revenue: 803200, avg_latency_ms: 41.8, p95_latency_ms: 112.1, p99_latency_ms: 158.0, error_rate_pct: 0.5, z_score: 0.15, health_status: "HEALTHY", processing_ms: 1.3 },
  { window_start: "12:00:20", window_end: "12:00:30", scenario: "moderate_spike", total_events: 1373, events_per_second: 137.3, active_users: 980, orders_created: 122, orders_per_minute: 732, payments_success: 114, payments_failed: 8, payment_success_pct: 93.1, conversion_rate_pct: 19.6, abandonment_pct: 28.4, avg_order_value: 26300, revenue: 2998200, avg_latency_ms: 84.5, p95_latency_ms: 226.1, p99_latency_ms: 312.0, error_rate_pct: 1.57, z_score: 3.12, health_status: "DEGRADED", processing_ms: 4.5 },
  { window_start: "12:00:30", window_end: "12:00:40", scenario: "heavy_flash_sale", total_events: 3121, events_per_second: 312.1, active_users: 1840, orders_created: 284, orders_per_minute: 1704, payments_success: 251, payments_failed: 33, payment_success_pct: 88.5, conversion_rate_pct: 20.1, abandonment_pct: 33.8, avg_order_value: 28450, revenue: 7140950, avg_latency_ms: 162.8, p95_latency_ms: 450.1, p99_latency_ms: 618.5, error_rate_pct: 3.82, z_score: 5.18, health_status: "CRITICAL", processing_ms: 10.9 },
  { window_start: "12:00:40", window_end: "12:00:50", scenario: "extreme_traffic", total_events: 5790, events_per_second: 579.0, active_users: 2390, orders_created: 472, orders_per_minute: 2832, payments_success: 389, payments_failed: 83, payment_success_pct: 82.4, conversion_rate_pct: 16.4, abandonment_pct: 43.9, avg_order_value: 27900, revenue: 10853100, avg_latency_ms: 312.4, p95_latency_ms: 914.5, p99_latency_ms: 1210.0, error_rate_pct: 7.04, z_score: 7.94, health_status: "CRITICAL", processing_ms: 21.8 },
  { window_start: "12:00:50", window_end: "12:01:00", scenario: "payment_failure_spike", total_events: 1768, events_per_second: 176.8, active_users: 1210, orders_created: 174, orders_per_minute: 1044, payments_success: 83, payments_failed: 91, payment_success_pct: 47.9, conversion_rate_pct: 11.2, abandonment_pct: 39.8, avg_order_value: 25800, revenue: 2141400, avg_latency_ms: 221.3, p95_latency_ms: 629.3, p99_latency_ms: 882.0, error_rate_pct: 6.03, z_score: 3.45, health_status: "CRITICAL", processing_ms: 7.1 },
  { window_start: "12:01:00", window_end: "12:01:10", scenario: "inventory_depletion", total_events: 2361, events_per_second: 236.1, active_users: 1490, orders_created: 228, orders_per_minute: 1368, payments_success: 213, payments_failed: 15, payment_success_pct: 93.7, conversion_rate_pct: 22.8, abandonment_pct: 19.8, avg_order_value: 31200, revenue: 6645600, avg_latency_ms: 134.2, p95_latency_ms: 378.9, p99_latency_ms: 514.0, error_rate_pct: 7.05, z_score: 4.12, health_status: "CRITICAL", processing_ms: 8.8 },
];

export const FALLBACK_PRODUCTS: ProductInventory[] = [
  { product_id: "SKU-104", name: "NovaBook Air 14 Laptop", category: "Laptops", base_price: 89999, flash_price: 62999, initial_stock: 65, current_stock: 0, units_sold: 65, depletion_rate: 39.0, sell_through_pct: 100.0, revenue: 4094935, is_hot_sku: true, status: "DEPLETED" },
  { product_id: "SKU-101", name: "Apex Pro 5G Smartphone", category: "Smartphones", base_price: 64999, flash_price: 42999, initial_stock: 120, current_stock: 12, units_sold: 108, depletion_rate: 64.8, sell_through_pct: 90.0, revenue: 4643892, is_hot_sku: true, status: "CRITICAL" },
  { product_id: "SKU-102", name: "AeroBuds ANC Wireless", category: "Audio", base_price: 8999, flash_price: 3499, initial_stock: 350, current_stock: 94, units_sold: 256, depletion_rate: 153.6, sell_through_pct: 73.1, revenue: 895744, is_hot_sku: true, status: "LOW" },
  { product_id: "SKU-106", name: "Lumina 4K 27-inch Monitor", category: "Monitors", base_price: 32999, flash_price: 21499, initial_stock: 90, current_stock: 52, units_sold: 38, depletion_rate: 22.8, sell_through_pct: 42.2, revenue: 816962, is_hot_sku: false, status: "HEALTHY" },
  { product_id: "SKU-103", name: "ChronoX Smart Watch S4", category: "Wearables", base_price: 19999, flash_price: 11999, initial_stock: 200, current_stock: 138, units_sold: 62, depletion_rate: 37.2, sell_through_pct: 31.0, revenue: 743938, is_hot_sku: false, status: "HEALTHY" },
  { product_id: "SKU-108", name: "SonicBar Mini Soundbar", category: "Audio", base_price: 14999, flash_price: 7999, initial_stock: 150, current_stock: 112, units_sold: 38, depletion_rate: 22.8, sell_through_pct: 25.3, revenue: 303962, is_hot_sku: false, status: "HEALTHY" },
  { product_id: "SKU-105", name: "PulseFit Mechanical Keyboard", category: "Peripherals", base_price: 6499, flash_price: 3799, initial_stock: 260, current_stock: 201, units_sold: 59, depletion_rate: 35.4, sell_through_pct: 22.7, revenue: 224141, is_hot_sku: false, status: "HEALTHY" },
  { product_id: "SKU-107", name: "VoltCharge 100W GaN Adapter", category: "Accessories", base_price: 3999, flash_price: 1799, initial_stock: 500, current_stock: 420, units_sold: 80, depletion_rate: 48.0, sell_through_pct: 16.0, revenue: 143920, is_hot_sku: false, status: "HEALTHY" },
];

export const FALLBACK_ALERTS: AlertItem[] = [
  { alert_id: "snap-1", alert_time: "2026-12-20T12:00:50Z", alert_type: "PAYMENT_FAILURE", severity: "CRITICAL", product_id: null, metric_value: 52.1, threshold_value: 15.0, message: "E5 benchmark: Elevated payment failure rate (52.1%) during simulated gateway outage.", resolved: false },
  { alert_id: "snap-2", alert_time: "2026-12-20T12:00:40Z", alert_type: "TRAFFIC_SPIKE", severity: "CRITICAL", product_id: null, metric_value: 579.0, threshold_value: 54.0, message: "E4 benchmark: Traffic spike detected at 579.0 EPS (Z=7.94 vs 40.0 EPS baseline).", resolved: false },
  { alert_id: "snap-3", alert_time: "2026-12-20T12:00:40Z", alert_type: "HIGH_LATENCY", severity: "CRITICAL", product_id: null, metric_value: 914.5, threshold_value: 220.0, message: "E4 benchmark: P95 tail latency reached 914.5 ms under extreme burst traffic.", resolved: false },
  { alert_id: "snap-4", alert_time: "2026-12-20T12:01:10Z", alert_type: "INVENTORY_LOW", severity: "CRITICAL", product_id: "SKU-104", metric_value: 0, threshold_value: 13.0, message: "E6 benchmark: SKU-104 inventory exhausted (0/65 units remaining).", resolved: false },
  { alert_id: "snap-5", alert_time: "2026-12-20T12:01:10Z", alert_type: "INVENTORY_LOW", severity: "CRITICAL", product_id: "SKU-101", metric_value: 12, threshold_value: 24.0, message: "E6 benchmark: SKU-101 inventory critical (12/120 units left, 10.0%).", resolved: false },
];

export const FALLBACK_ANALYTICS: AnalyticsPayload = {
  funnel: [
    { stage: "Product Views", event_type: "product_view", count: 52410 },
    { stage: "Product Clicks", event_type: "product_click", count: 34820 },
    { stage: "Add to Cart", event_type: "add_to_cart", count: 17120 },
    { stage: "Orders Created", event_type: "order_created", count: 13280 },
    { stage: "Payments Succeeded", event_type: "payment_success", count: 11264 },
  ],
  checkout_abandonments: 5376,
  payment_failure_reasons: [
    { reason: "GATEWAY_TIMEOUT", count: 642 },
    { reason: "BANK_DECLINED", count: 448 },
    { reason: "UPI_AUTH_FAILED", count: 396 },
    { reason: "RATE_LIMIT_EXCEEDED", count: 312 },
    { reason: "INSUFFICIENT_FUNDS", count: 218 },
  ],
  top_products: FALLBACK_PRODUCTS.slice(0, 5),
  all_products: FALLBACK_PRODUCTS,
};

export const FALLBACK_SIM_STATUS: SimStatus = {
  running: false,
  active_scenario: "heavy_flash_sale",
  rate_eps: 320,
  windows_processed: 60,
  total_events_emitted: 152000,
  duplicates_dropped: 2811,
  late_events_dropped: 1088,
  pipeline_mode: "benchmark_snapshot",
  kafka_configured: false,
  available_scenarios: [
    { name: "normal", label: "Normal Traffic", description: "Steady baseline traffic", default_eps: 40 },
    { name: "moderate_spike", label: "Moderate Spike", description: "Early flash-sale wave", default_eps: 140 },
    { name: "heavy_flash_sale", label: "Heavy Flash Sale", description: "Peak hot-SKU demand", default_eps: 320 },
    { name: "extreme_traffic", label: "Extreme Traffic", description: "Saturation-level burst", default_eps: 600 },
    { name: "payment_failure_spike", label: "Payment Failure Spike", description: "Simulated gateway outage", default_eps: 180 },
    { name: "inventory_depletion", label: "Inventory Depletion", description: "Rapid stockout pressure", default_eps: 240 },
  ],
};
