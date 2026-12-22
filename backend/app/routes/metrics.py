"""Analytical & monitoring API endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Alert, OrderRecord, PaymentRecord
from ..services.analytics import (
    get_funnel_and_analytics,
    get_overview_metrics,
    get_products_and_inventory,
    get_traffic_timeseries,
)

router = APIRouter(tags=["Monitoring & Analytics"])


@router.get("/metrics")
def read_metrics(db: Session = Depends(get_db)):
    return get_overview_metrics(db)


@router.get("/traffic")
def read_traffic(limit: int = Query(default=40, ge=5, le=200), db: Session = Depends(get_db)):
    return {"windows": get_traffic_timeseries(db, limit=limit)}


@router.get("/orders")
def read_orders(limit: int = Query(default=40, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(OrderRecord).order_by(desc(OrderRecord.created_at)).limit(limit).all()
    return {
        "orders": [
            {
                "order_id": r.order_id,
                "user_id": r.user_id,
                "product_id": r.product_id,
                "quantity": r.quantity,
                "amount": r.amount,
                "status": r.status,
                "created_at": r.created_at,
            }
            for r in rows
        ]
    }


@router.get("/payments")
def read_payments(limit: int = Query(default=40, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(PaymentRecord).order_by(desc(PaymentRecord.attempted_at)).limit(limit).all()
    return {
        "payments": [
            {
                "payment_id": r.payment_id,
                "order_id": r.order_id,
                "amount": r.amount,
                "status": r.status,
                "latency_ms": r.latency_ms,
                "failure_reason": r.failure_reason,
                "attempted_at": r.attempted_at,
            }
            for r in rows
        ]
    }


@router.get("/inventory")
def read_inventory(db: Session = Depends(get_db)):
    return {"items": get_products_and_inventory(db)}


@router.get("/products")
def read_products(db: Session = Depends(get_db)):
    return {"products": get_products_and_inventory(db)}


@router.get("/alerts")
def read_alerts(limit: int = Query(default=40, ge=1, le=200), db: Session = Depends(get_db)):
    rows = db.query(Alert).order_by(desc(Alert.alert_time)).limit(limit).all()
    return {
        "alerts": [
            {
                "alert_id": r.alert_id,
                "alert_time": r.alert_time,
                "alert_type": r.alert_type,
                "severity": r.severity,
                "product_id": r.product_id,
                "metric_value": r.metric_value,
                "threshold_value": r.threshold_value,
                "message": r.message,
                "resolved": r.resolved,
            }
            for r in rows
        ]
    }


@router.get("/analytics")
def read_analytics(db: Session = Depends(get_db)):
    return get_funnel_and_analytics(db)
