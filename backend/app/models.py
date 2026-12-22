"""SQLAlchemy ORM models mirroring database/schema.sql."""
from __future__ import annotations

from sqlalchemy import (
    Boolean,
    Column,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)

from .database import Base


class Product(Base):
    __tablename__ = "products"

    product_id = Column(String(64), primary_key=True)
    name = Column(String(160), nullable=False)
    category = Column(String(80), nullable=False)
    base_price = Column(Float, nullable=False)
    flash_price = Column(Float, nullable=False)
    initial_stock = Column(Integer, nullable=False)
    is_hot_sku = Column(Boolean, nullable=False, default=False)


class Inventory(Base):
    __tablename__ = "inventory"

    product_id = Column(String(64), ForeignKey("products.product_id"), primary_key=True)
    current_stock = Column(Integer, nullable=False)
    reserved_stock = Column(Integer, nullable=False, default=0)
    units_sold = Column(Integer, nullable=False, default=0)
    depletion_rate = Column(Float, nullable=False, default=0.0)
    status = Column(String(24), nullable=False, default="HEALTHY")
    last_updated = Column(String(64), nullable=False)


class EventRecord(Base):
    __tablename__ = "events"

    event_id = Column(String(64), primary_key=True)
    event_time = Column(String(64), nullable=False, index=True)
    session_id = Column(String(64), nullable=False, index=True)
    user_id = Column(String(64), nullable=False)
    product_id = Column(String(64), nullable=False, index=True)
    event_type = Column(String(40), nullable=False, index=True)
    status_code = Column(Integer, nullable=False, default=200)
    latency_ms = Column(Float, nullable=False, default=0.0)
    order_id = Column(String(64), nullable=True)
    quantity = Column(Integer, nullable=False, default=1)
    order_amount = Column(Float, nullable=False, default=0.0)
    failure_reason = Column(String(120), nullable=True)
    scenario = Column(String(40), nullable=False, default="normal")


class OrderRecord(Base):
    __tablename__ = "orders"

    order_id = Column(String(64), primary_key=True)
    user_id = Column(String(64), nullable=False)
    session_id = Column(String(64), nullable=False)
    product_id = Column(String(64), nullable=False, index=True)
    quantity = Column(Integer, nullable=False, default=1)
    amount = Column(Float, nullable=False, default=0.0)
    status = Column(String(24), nullable=False, default="CREATED")
    created_at = Column(String(64), nullable=False, index=True)


class PaymentRecord(Base):
    __tablename__ = "payments"

    payment_id = Column(String(64), primary_key=True)
    order_id = Column(String(64), nullable=False)
    user_id = Column(String(64), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)
    status = Column(String(24), nullable=False)
    latency_ms = Column(Float, nullable=False, default=0.0)
    failure_reason = Column(String(120), nullable=True)
    attempted_at = Column(String(64), nullable=False, index=True)


class AggregatedMetric(Base):
    __tablename__ = "aggregated_metrics"

    id = Column(Integer, primary_key=True, autoincrement=True)
    window_start = Column(String(64), nullable=False, index=True)
    window_end = Column(String(64), nullable=False)
    scenario = Column(String(40), nullable=False, default="normal")
    total_events = Column(Integer, nullable=False)
    events_per_second = Column(Float, nullable=False)
    active_users = Column(Integer, nullable=False)
    orders_created = Column(Integer, nullable=False)
    orders_per_minute = Column(Float, nullable=False)
    payments_success = Column(Integer, nullable=False)
    payments_failed = Column(Integer, nullable=False)
    payment_success_pct = Column(Float, nullable=False)
    conversion_rate_pct = Column(Float, nullable=False)
    abandonment_pct = Column(Float, nullable=False)
    avg_order_value = Column(Float, nullable=False)
    revenue = Column(Float, nullable=False)
    avg_latency_ms = Column(Float, nullable=False)
    p95_latency_ms = Column(Float, nullable=False)
    p99_latency_ms = Column(Float, nullable=False)
    error_rate_pct = Column(Float, nullable=False)
    z_score = Column(Float, nullable=False, default=0.0)
    health_status = Column(String(24), nullable=False, default="HEALTHY")
    processing_ms = Column(Float, nullable=False, default=0.0)
    pipeline_mode = Column(String(32), nullable=False, default="local_stream")


class Alert(Base):
    __tablename__ = "alerts"

    alert_id = Column(String(64), primary_key=True)
    alert_time = Column(String(64), nullable=False, index=True)
    alert_type = Column(String(48), nullable=False)
    severity = Column(String(16), nullable=False)
    product_id = Column(String(64), nullable=True)
    metric_value = Column(Float, nullable=False)
    threshold_value = Column(Float, nullable=False)
    message = Column(Text, nullable=False)
    resolved = Column(Boolean, nullable=False, default=False)
