"""Analytical query service computing overview KPIs, funnel, and product sales."""
from __future__ import annotations

from typing import Dict, List
from sqlalchemy import desc, func
from sqlalchemy.orm import Session

from ..models import (
    AggregatedMetric,
    Alert,
    EventRecord,
    Inventory,
    OrderRecord,
    PaymentRecord,
    Product,
)


def get_overview_metrics(db: Session) -> Dict:
    total_events = db.query(func.count(EventRecord.event_id)).scalar() or 0
    active_users = db.query(func.count(func.distinct(EventRecord.session_id))).scalar() or 0
    total_orders = db.query(func.count(OrderRecord.order_id)).scalar() or 0
    paid_orders = db.query(func.count(OrderRecord.order_id)).filter(OrderRecord.status == "PAID").scalar() or 0
    pay_success = db.query(func.count(PaymentRecord.payment_id)).filter(PaymentRecord.status == "SUCCESS").scalar() or 0
    pay_failed = db.query(func.count(PaymentRecord.payment_id)).filter(PaymentRecord.status == "FAILURE").scalar() or 0
    revenue = float(
        db.query(func.coalesce(func.sum(PaymentRecord.amount), 0.0))
        .filter(PaymentRecord.status == "SUCCESS")
        .scalar()
        or 0.0
    )
    unique_viewers = (
        db.query(func.count(func.distinct(EventRecord.session_id)))
        .filter(EventRecord.event_type == "product_view")
        .scalar()
        or 0
    )
    carts_created = db.query(func.count(EventRecord.event_id)).filter(EventRecord.event_type == "add_to_cart").scalar() or 0
    carts_abandoned = (
        db.query(func.count(EventRecord.event_id))
        .filter(EventRecord.event_type == "checkout_abandonment")
        .scalar()
        or 0
    )

    latest = db.query(AggregatedMetric).order_by(desc(AggregatedMetric.id)).first()
    active_alerts = db.query(func.count(Alert.alert_id)).filter(Alert.resolved == False).scalar() or 0  # noqa: E712

    conv_rate = round((paid_orders / unique_viewers) * 100.0, 2) if unique_viewers > 0 else 0.0
    pay_rate = round((pay_success / (pay_success + pay_failed)) * 100.0, 2) if (pay_success + pay_failed) > 0 else 100.0
    abandon_rate = round((carts_abandoned / carts_created) * 100.0, 2) if carts_created > 0 else 0.0
    aov = round(revenue / pay_success, 2) if pay_success > 0 else 0.0

    return {
        "total_events": int(total_events),
        "active_users": int(active_users),
        "total_orders": int(total_orders),
        "paid_orders": int(paid_orders),
        "successful_payments": int(pay_success),
        "failed_payments": int(pay_failed),
        "revenue": round(revenue, 2),
        "conversion_rate_pct": conv_rate,
        "payment_success_pct": pay_rate,
        "cart_abandonment_pct": abandon_rate,
        "avg_order_value": aov,
        "active_alerts": int(active_alerts),
        "current_eps": latest.events_per_second if latest else 0.0,
        "current_p95_latency_ms": latest.p95_latency_ms if latest else 0.0,
        "current_error_rate_pct": latest.error_rate_pct if latest else 0.0,
        "current_z_score": latest.z_score if latest else 0.0,
        "health_status": latest.health_status if latest else "HEALTHY",
        "pipeline_mode": latest.pipeline_mode if latest else "local_stream",
    }


def get_traffic_timeseries(db: Session, limit: int = 40) -> List[Dict]:
    rows = (
        db.query(AggregatedMetric)
        .order_by(desc(AggregatedMetric.id))
        .limit(limit)
        .all()
    )
    rows.reverse()
    return [
        {
            "window_start": r.window_start,
            "window_end": r.window_end,
            "scenario": r.scenario,
            "total_events": r.total_events,
            "events_per_second": r.events_per_second,
            "active_users": r.active_users,
            "orders_created": r.orders_created,
            "orders_per_minute": r.orders_per_minute,
            "payments_success": r.payments_success,
            "payments_failed": r.payments_failed,
            "payment_success_pct": r.payment_success_pct,
            "conversion_rate_pct": r.conversion_rate_pct,
            "abandonment_pct": r.abandonment_pct,
            "avg_order_value": r.avg_order_value,
            "revenue": r.revenue,
            "avg_latency_ms": r.avg_latency_ms,
            "p95_latency_ms": r.p95_latency_ms,
            "p99_latency_ms": r.p99_latency_ms,
            "error_rate_pct": r.error_rate_pct,
            "z_score": r.z_score,
            "health_status": r.health_status,
            "processing_ms": r.processing_ms,
        }
        for r in rows
    ]


def get_products_and_inventory(db: Session) -> List[Dict]:
    rows = (
        db.query(Product, Inventory)
        .join(Inventory, Product.product_id == Inventory.product_id)
        .all()
    )
    out = []
    for p, i in rows:
        sell_through = round((i.units_sold / max(p.initial_stock, 1)) * 100.0, 2)
        revenue = round(i.units_sold * p.flash_price, 2)
        out.append(
            {
                "product_id": p.product_id,
                "name": p.name,
                "category": p.category,
                "base_price": p.base_price,
                "flash_price": p.flash_price,
                "initial_stock": p.initial_stock,
                "current_stock": i.current_stock,
                "units_sold": i.units_sold,
                "depletion_rate": i.depletion_rate,
                "sell_through_pct": sell_through,
                "revenue": revenue,
                "is_hot_sku": p.is_hot_sku,
                "status": i.status,
                "last_updated": i.last_updated,
            }
        )
    out.sort(key=lambda x: x["revenue"], reverse=True)
    return out


def get_funnel_and_analytics(db: Session) -> Dict:
    stage_order = [
        ("product_view", "Product Views"),
        ("product_click", "Product Clicks"),
        ("add_to_cart", "Add to Cart"),
        ("order_created", "Orders Created"),
        ("payment_success", "Payments Succeeded"),
    ]
    funnel = []
    for etype, label in stage_order:
        cnt = db.query(func.count(EventRecord.event_id)).filter(EventRecord.event_type == etype).scalar() or 0
        funnel.append({"stage": label, "event_type": etype, "count": int(cnt)})

    abandoned = (
        db.query(func.count(EventRecord.event_id))
        .filter(EventRecord.event_type == "checkout_abandonment")
        .scalar()
        or 0
    )
    failure_reasons = (
        db.query(PaymentRecord.failure_reason, func.count(PaymentRecord.payment_id))
        .filter(PaymentRecord.status == "FAILURE")
        .group_by(PaymentRecord.failure_reason)
        .all()
    )
    products = get_products_and_inventory(db)
    return {
        "funnel": funnel,
        "checkout_abandonments": int(abandoned),
        "payment_failure_reasons": [
            {"reason": r or "UNKNOWN", "count": int(c)} for r, c in failure_reasons
        ],
        "top_products": products[:5],
        "all_products": products,
    }
