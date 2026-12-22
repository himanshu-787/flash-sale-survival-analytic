"""Mathematical metrics, Z-score spike detection, and health state classifier."""
from __future__ import annotations

from collections import deque
from dataclasses import dataclass, asdict
from typing import Deque, Dict, List, Optional, Tuple
import math
import uuid


@dataclass
class AlertRecord:
    alert_id: str
    alert_time: str
    alert_type: str
    severity: str
    product_id: Optional[str]
    metric_value: float
    threshold_value: float
    message: str
    resolved: bool = False

    def to_dict(self) -> Dict:
        return asdict(self)


def percentile(values: List[float], q: float) -> float:
    """Linear-interpolated percentile matching numpy/Spark semantics."""
    if not values:
        return 0.0
    s = sorted(values)
    idx = (len(s) - 1) * (q / 100.0)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(float(s[lo]), 2)
    return round(float(s[lo] + (s[hi] - s[lo]) * (idx - lo)), 2)


def compute_eps(total_events: int, window_seconds: float) -> float:
    return round(total_events / max(window_seconds, 1e-6), 2)


def compute_conversion_rate(successful_orders: int, unique_visitors: int) -> float:
    if unique_visitors <= 0:
        return 0.0
    return round((successful_orders / unique_visitors) * 100.0, 2)


def compute_payment_success_rate(successful_payments: int, total_attempts: int) -> float:
    if total_attempts <= 0:
        return 100.0
    return round((successful_payments / total_attempts) * 100.0, 2)


def compute_aov(total_revenue: float, successful_orders: int) -> float:
    if successful_orders <= 0:
        return 0.0
    return round(total_revenue / successful_orders, 2)


def compute_cart_abandonment_rate(carts_not_converted: int, total_carts: int) -> float:
    if total_carts <= 0:
        return 0.0
    return round(max(0.0, min(100.0, (carts_not_converted / total_carts) * 100.0)), 2)


def compute_error_rate(failed_ops: int, total_ops: int) -> float:
    if total_ops <= 0:
        return 0.0
    return round((failed_ops / total_ops) * 100.0, 2)


def compute_inventory_depletion_rate(initial_stock: int, current_stock: int, elapsed_minutes: float) -> float:
    sold = max(0, initial_stock - current_stock)
    return round(sold / max(elapsed_minutes, 1e-6), 2)


class RollingZScoreDetector:
    """Rolling baseline Z-score traffic spike detector: Z = (x - mu) / sigma."""

    def __init__(self, window_size: int = 12, threshold: float = 2.5, min_samples: int = 4) -> None:
        self.window_size = window_size
        self.threshold = threshold
        self.min_samples = min_samples
        self.history: Deque[float] = deque(maxlen=window_size)

    def evaluate(self, current_value: float) -> Tuple[float, bool, float]:
        """Return (z_score, is_spike, baseline_mean) without polluting baseline with spikes."""
        if len(self.history) < self.min_samples:
            mean = sum(self.history) / len(self.history) if self.history else current_value
            self.history.append(current_value)
            return 0.0, False, round(mean, 2)

        mu = sum(self.history) / len(self.history)
        variance = sum((x - mu) ** 2 for x in self.history) / len(self.history)
        sigma = math.sqrt(variance)
        # Guard against near-zero variance during steady baselines
        effective_sigma = max(sigma, mu * 0.08, 1.0)
        z = (current_value - mu) / effective_sigma
        is_spike = z >= self.threshold and current_value > mu * 1.35
        if not is_spike:
            self.history.append(current_value)
        return round(z, 2), is_spike, round(mu, 2)


def classify_health(
    error_rate_pct: float,
    p95_latency_ms: float,
    payment_success_pct: float,
    is_spike: bool,
) -> str:
    if error_rate_pct >= 8.0 or p95_latency_ms >= 350.0 or payment_success_pct < 75.0:
        return "CRITICAL"
    if error_rate_pct >= 3.0 or p95_latency_ms >= 180.0 or payment_success_pct < 90.0 or is_spike:
        return "DEGRADED"
    return "HEALTHY"


def evaluate_alerts(
    window_end_iso: str,
    eps: float,
    z_score: float,
    is_spike: bool,
    baseline_eps: float,
    payment_success_pct: float,
    payment_attempts: int,
    p95_latency_ms: float,
    error_rate_pct: float,
    low_stock_skus: List[Tuple[str, int, int]],
    bot_event_share: float = 0.0,
) -> List[AlertRecord]:
    alerts: List[AlertRecord] = []
    if is_spike:
        alerts.append(
            AlertRecord(
                alert_id=f"alt_{uuid.uuid4().hex[:12]}",
                alert_time=window_end_iso,
                alert_type="TRAFFIC_SPIKE",
                severity="CRITICAL" if z_score >= 4.0 else "WARNING",
                product_id=None,
                metric_value=eps,
                threshold_value=round(baseline_eps * 1.35, 2),
                message=f"Traffic spike detected: {eps:.1f} EPS (Z={z_score:.2f}, baseline {baseline_eps:.1f} EPS).",
            )
        )
    if payment_attempts >= 3 and payment_success_pct < 85.0:
        alerts.append(
            AlertRecord(
                alert_id=f"alt_{uuid.uuid4().hex[:12]}",
                alert_time=window_end_iso,
                alert_type="PAYMENT_FAILURE",
                severity="CRITICAL" if payment_success_pct < 65.0 else "WARNING",
                product_id=None,
                metric_value=round(100.0 - payment_success_pct, 2),
                threshold_value=15.0,
                message=f"Elevated payment failure rate: {100.0 - payment_success_pct:.1f}% across {payment_attempts} attempts.",
            )
        )
    if p95_latency_ms >= 220.0:
        alerts.append(
            AlertRecord(
                alert_id=f"alt_{uuid.uuid4().hex[:12]}",
                alert_time=window_end_iso,
                alert_type="HIGH_LATENCY",
                severity="CRITICAL" if p95_latency_ms >= 350.0 else "WARNING",
                product_id=None,
                metric_value=p95_latency_ms,
                threshold_value=220.0,
                message=f"Tail latency degradation: P95 reached {p95_latency_ms:.1f} ms (error rate {error_rate_pct:.1f}%).",
            )
        )
    for sku, current, initial in low_stock_skus:
        pct_left = (current / max(initial, 1)) * 100.0
        alerts.append(
            AlertRecord(
                alert_id=f"alt_{uuid.uuid4().hex[:12]}",
                alert_time=window_end_iso,
                alert_type="INVENTORY_LOW",
                severity="CRITICAL" if current == 0 or pct_left < 10.0 else "WARNING",
                product_id=sku,
                metric_value=float(current),
                threshold_value=round(initial * 0.2, 1),
                message=f"{sku} inventory critical: {current}/{initial} units left ({pct_left:.1f}%).",
            )
        )
    if bot_event_share >= 0.25:
        alerts.append(
            AlertRecord(
                alert_id=f"alt_{uuid.uuid4().hex[:12]}",
                alert_time=window_end_iso,
                alert_type="SUSPICIOUS_ACTIVITY",
                severity="WARNING",
                product_id=None,
                metric_value=round(bot_event_share * 100.0, 1),
                threshold_value=25.0,
                message=f"Suspicious bot-like traffic detected: {bot_event_share * 100.0:.1f}% of events from automated IDs.",
            )
        )
    return alerts
