-- =============================================================================
-- Flash Sale Survival, Monitoring and Analytics (CS414 - IIIT Raichur)
-- PostgreSQL Analytical & Application Schema
-- =============================================================================

CREATE TABLE IF NOT EXISTS users (
    user_id         VARCHAR(64) PRIMARY KEY,
    segment         VARCHAR(32) NOT NULL DEFAULT 'standard',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS products (
    product_id      VARCHAR(64) PRIMARY KEY,
    name            VARCHAR(160) NOT NULL,
    category        VARCHAR(80) NOT NULL,
    base_price      NUMERIC(10, 2) NOT NULL CHECK (base_price >= 0),
    flash_price     NUMERIC(10, 2) NOT NULL CHECK (flash_price >= 0),
    initial_stock   INTEGER NOT NULL CHECK (initial_stock >= 0),
    is_hot_sku      BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS inventory (
    product_id      VARCHAR(64) PRIMARY KEY REFERENCES products(product_id) ON DELETE CASCADE,
    current_stock   INTEGER NOT NULL CHECK (current_stock >= 0),
    reserved_stock  INTEGER NOT NULL DEFAULT 0 CHECK (reserved_stock >= 0),
    units_sold      INTEGER NOT NULL DEFAULT 0 CHECK (units_sold >= 0),
    depletion_rate  DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    status          VARCHAR(24) NOT NULL DEFAULT 'HEALTHY',
    last_updated    TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS events (
    event_id        VARCHAR(64) PRIMARY KEY,
    event_time      TIMESTAMPTZ NOT NULL,
    ingest_time     TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    session_id      VARCHAR(64) NOT NULL,
    user_id         VARCHAR(64) NOT NULL,
    product_id      VARCHAR(64) NOT NULL,
    event_type      VARCHAR(40) NOT NULL,
    status_code     INTEGER NOT NULL DEFAULT 200,
    latency_ms      DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    order_id        VARCHAR(64),
    quantity        INTEGER NOT NULL DEFAULT 1,
    order_amount    NUMERIC(12, 2) NOT NULL DEFAULT 0.0,
    scenario        VARCHAR(40) NOT NULL DEFAULT 'normal',
    partition_key   VARCHAR(64),
    is_duplicate    BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_events_event_time ON events(event_time);
CREATE INDEX IF NOT EXISTS idx_events_product_id ON events(product_id);
CREATE INDEX IF NOT EXISTS idx_events_event_type ON events(event_type);
CREATE INDEX IF NOT EXISTS idx_events_session_id ON events(session_id);

CREATE TABLE IF NOT EXISTS orders (
    order_id        VARCHAR(64) PRIMARY KEY,
    user_id         VARCHAR(64) NOT NULL,
    session_id      VARCHAR(64) NOT NULL,
    product_id      VARCHAR(64) NOT NULL,
    quantity        INTEGER NOT NULL CHECK (quantity > 0),
    amount          NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status          VARCHAR(24) NOT NULL, -- CREATED, PAID, FAILED, ABANDONED
    created_at      TIMESTAMPTZ NOT NULL,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_product_id ON orders(product_id);

CREATE TABLE IF NOT EXISTS payments (
    payment_id      VARCHAR(64) PRIMARY KEY,
    order_id        VARCHAR(64) NOT NULL,
    user_id         VARCHAR(64) NOT NULL,
    amount          NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status          VARCHAR(24) NOT NULL, -- SUCCESS, FAILURE
    latency_ms      DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    failure_reason  VARCHAR(120),
    attempted_at    TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_payments_attempted_at ON payments(attempted_at);

CREATE TABLE IF NOT EXISTS aggregated_metrics (
    id                  BIGSERIAL PRIMARY KEY,
    window_start        TIMESTAMPTZ NOT NULL,
    window_end          TIMESTAMPTZ NOT NULL,
    scenario            VARCHAR(40) NOT NULL DEFAULT 'normal',
    total_events        INTEGER NOT NULL,
    events_per_second   DOUBLE PRECISION NOT NULL,
    active_users        INTEGER NOT NULL,
    orders_created      INTEGER NOT NULL,
    orders_per_minute   DOUBLE PRECISION NOT NULL,
    payments_success    INTEGER NOT NULL,
    payments_failed     INTEGER NOT NULL,
    payment_success_pct DOUBLE PRECISION NOT NULL,
    conversion_rate_pct DOUBLE PRECISION NOT NULL,
    abandonment_pct     DOUBLE PRECISION NOT NULL,
    avg_order_value     DOUBLE PRECISION NOT NULL,
    revenue             DOUBLE PRECISION NOT NULL,
    avg_latency_ms      DOUBLE PRECISION NOT NULL,
    p95_latency_ms      DOUBLE PRECISION NOT NULL,
    p99_latency_ms      DOUBLE PRECISION NOT NULL,
    error_rate_pct      DOUBLE PRECISION NOT NULL,
    z_score             DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    health_status       VARCHAR(24) NOT NULL DEFAULT 'HEALTHY',
    pipeline_mode       VARCHAR(32) NOT NULL DEFAULT 'local_stream',
    UNIQUE(window_start, window_end, scenario)
);

CREATE INDEX IF NOT EXISTS idx_agg_window_start ON aggregated_metrics(window_start);

CREATE TABLE IF NOT EXISTS alerts (
    alert_id        VARCHAR(64) PRIMARY KEY,
    alert_time      TIMESTAMPTZ NOT NULL,
    alert_type      VARCHAR(48) NOT NULL, -- TRAFFIC_SPIKE, PAYMENT_FAILURE, INVENTORY_LOW, HIGH_LATENCY, SUSPICIOUS_ACTIVITY
    severity        VARCHAR(16) NOT NULL, -- INFO, WARNING, CRITICAL
    product_id      VARCHAR(64),
    metric_value    DOUBLE PRECISION NOT NULL,
    threshold_value DOUBLE PRECISION NOT NULL,
    message         TEXT NOT NULL,
    resolved        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS idx_alerts_alert_time ON alerts(alert_time);
