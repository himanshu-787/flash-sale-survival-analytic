-- =============================================================================
-- Sample Analytical Queries for Flash Sale Survival, Monitoring & Analytics
-- =============================================================================

-- 1. Live window throughput, latency & payment health (last 20 windows)
SELECT
    window_start,
    window_end,
    events_per_second,
    active_users,
    avg_latency_ms,
    p95_latency_ms,
    error_rate_pct,
    payment_success_pct,
    conversion_rate_pct,
    z_score,
    health_status
FROM aggregated_metrics
ORDER BY window_start DESC
LIMIT 20;

-- 2. Product-wise flash-sale revenue and units sold
SELECT
    p.product_id,
    p.name,
    p.category,
    p.flash_price,
    i.units_sold,
    i.current_stock,
    p.initial_stock,
    ROUND((i.units_sold::NUMERIC / NULLIF(p.initial_stock, 0)) * 100, 2) AS sell_through_pct,
    ROUND((i.units_sold * p.flash_price)::NUMERIC, 2) AS revenue
FROM products p
JOIN inventory i ON p.product_id = i.product_id
ORDER BY revenue DESC;

-- 3. Conversion funnel counts across event lifecycle
SELECT
    event_type,
    COUNT(*) AS event_count,
    COUNT(DISTINCT session_id) AS unique_sessions
FROM events
WHERE event_type IN (
    'product_view',
    'product_click',
    'add_to_cart',
    'order_created',
    'payment_success',
    'payment_failure',
    'checkout_abandonment'
)
GROUP BY event_type
ORDER BY event_count DESC;

-- 4. Products approaching stockout (< 20% remaining)
SELECT
    p.product_id,
    p.name,
    i.current_stock,
    p.initial_stock,
    i.depletion_rate,
    i.status
FROM inventory i
JOIN products p ON p.product_id = i.product_id
WHERE i.current_stock::NUMERIC / NULLIF(p.initial_stock, 0) < 0.20
ORDER BY i.current_stock ASC;

-- 5. Active critical and warning alerts
SELECT
    alert_time,
    alert_type,
    severity,
    product_id,
    metric_value,
    threshold_value,
    message
FROM alerts
WHERE resolved = FALSE
ORDER BY alert_time DESC
LIMIT 50;
