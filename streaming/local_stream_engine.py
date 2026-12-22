"""Local Python windowed stream processor mirroring Spark Structured Streaming semantics.

Provides exact event-time windowing, deduplication, watermarking, Z-score anomaly detection,
and Parquet archival for local execution, automated testing, and reproducible benchmarking
when a Docker/Kafka/Spark cluster is not running.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple
import time

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .aggregations import (
    AlertRecord,
    RollingZScoreDetector,
    classify_health,
    compute_aov,
    compute_cart_abandonment_rate,
    compute_conversion_rate,
    compute_eps,
    compute_error_rate,
    compute_payment_success_rate,
    evaluate_alerts,
    percentile,
)


class LocalWindowStreamProcessor:
    """In-process streaming engine implementing identical window semantics to spark_consumer.py."""

    def __init__(
        self,
        window_seconds: int = 10,
        watermark_seconds: int = 15,
        parquet_dir: Optional[str] = None,
    ) -> None:
        self.window_seconds = window_seconds
        self.watermark_seconds = watermark_seconds
        self.parquet_dir = Path(parquet_dir) if parquet_dir else None
        self.seen_event_ids: Set[str] = set()
        self.duplicates_dropped: int = 0
        self.late_events_dropped: int = 0
        self.max_event_ts: Optional[datetime] = None
        self.z_detector = RollingZScoreDetector(window_size=12, threshold=2.5, min_samples=3)
        self.batch_counter: int = 0

    def reset(self) -> None:
        self.seen_event_ids.clear()
        self.duplicates_dropped = 0
        self.late_events_dropped = 0
        self.max_event_ts = None
        self.z_detector = RollingZScoreDetector(window_size=12, threshold=2.5, min_samples=3)
        self.batch_counter = 0

    def process_window(
        self,
        raw_events: List[Dict],
        window_start: datetime,
        window_end: datetime,
        scenario: str,
        initial_stock_map: Dict[str, int],
        current_stock_map: Dict[str, int],
    ) -> Tuple[Dict, List[AlertRecord], List[Dict], float]:
        """Process one micro-batch window and return (metrics, alerts, clean_events, proc_ms)."""
        t0 = time.perf_counter()
        clean: List[Dict] = []

        for evt in raw_events:
            eid = evt.get("event_id")
            if not eid:
                continue
            if eid in self.seen_event_ids:
                self.duplicates_dropped += 1
                continue
            try:
                ts = datetime.fromisoformat(evt["event_time"].replace("Z", "+00:00"))
            except Exception:
                continue

            if self.max_event_ts is None or ts > self.max_event_ts:
                self.max_event_ts = ts
            watermark = self.max_event_ts - timedelta(seconds=self.watermark_seconds)
            if ts < watermark:
                self.late_events_dropped += 1
                continue

            self.seen_event_ids.add(eid)
            clean.append(evt)

        total_events = len(clean)
        latencies = [float(e.get("latency_ms", 0.0)) for e in clean]
        sessions = {e.get("session_id") for e in clean if e.get("session_id")}
        view_sessions = {e.get("session_id") for e in clean if e.get("event_type") == "product_view"}
        orders_created = sum(1 for e in clean if e.get("event_type") == "order_created")
        payments_ok = [e for e in clean if e.get("event_type") == "payment_success"]
        payments_fail = sum(1 for e in clean if e.get("event_type") == "payment_failure")
        carts_created = sum(1 for e in clean if e.get("event_type") == "add_to_cart")
        carts_abandoned = sum(1 for e in clean if e.get("event_type") == "checkout_abandonment")
        failed_ops = sum(1 for e in clean if int(e.get("status_code", 200)) >= 400)
        bot_events = sum(1 for e in clean if str(e.get("user_id", "")).startswith("bot_"))

        revenue = round(sum(float(e.get("order_amount", 0.0)) for e in payments_ok), 2)
        eps = compute_eps(total_events, self.window_seconds)
        orders_per_min = round((orders_created / max(self.window_seconds, 1)) * 60.0, 2)
        pay_attempts = len(payments_ok) + payments_fail
        pay_success_pct = compute_payment_success_rate(len(payments_ok), pay_attempts)
        conv_pct = compute_conversion_rate(len(payments_ok), len(view_sessions))
        abandon_pct = compute_cart_abandonment_rate(carts_abandoned, carts_created)
        aov = compute_aov(revenue, len(payments_ok))
        avg_lat = round(sum(latencies) / len(latencies), 2) if latencies else 0.0
        p95_lat = percentile(latencies, 95)
        p99_lat = percentile(latencies, 99)
        err_pct = compute_error_rate(failed_ops, total_events)

        z_score, is_spike, baseline_eps = self.z_detector.evaluate(eps)
        health = classify_health(err_pct, p95_lat, pay_success_pct, is_spike)

        low_stock_skus = [
            (sku, cur, initial_stock_map.get(sku, cur))
            for sku, cur in current_stock_map.items()
            if initial_stock_map.get(sku, 0) > 0 and (cur / initial_stock_map[sku]) <= 0.20
        ]

        alerts = evaluate_alerts(
            window_end_iso=window_end.isoformat(),
            eps=eps,
            z_score=z_score,
            is_spike=is_spike,
            baseline_eps=baseline_eps,
            payment_success_pct=pay_success_pct,
            payment_attempts=pay_attempts,
            p95_latency_ms=p95_lat,
            error_rate_pct=err_pct,
            low_stock_skus=low_stock_skus,
            bot_event_share=(bot_events / total_events) if total_events > 0 else 0.0,
        )

        # Write partitioned Parquet archive if enabled
        if self.parquet_dir and clean:
            self.parquet_dir.mkdir(parents=True, exist_ok=True)
            df = pd.DataFrame(clean)
            table = pa.Table.from_pandas(df, preserve_index=False)
            pq.write_table(table, self.parquet_dir / f"batch_{self.batch_counter:05d}.parquet")
            self.batch_counter += 1

        proc_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        metrics = {
            "window_start": window_start.isoformat(),
            "window_end": window_end.isoformat(),
            "scenario": scenario,
            "total_events": total_events,
            "events_per_second": eps,
            "active_users": len(sessions),
            "orders_created": orders_created,
            "orders_per_minute": orders_per_min,
            "payments_success": len(payments_ok),
            "payments_failed": payments_fail,
            "payment_success_pct": pay_success_pct,
            "conversion_rate_pct": conv_pct,
            "abandonment_pct": abandon_pct,
            "avg_order_value": aov,
            "revenue": revenue,
            "avg_latency_ms": avg_lat,
            "p95_latency_ms": p95_lat,
            "p99_latency_ms": p99_lat,
            "error_rate_pct": err_pct,
            "z_score": z_score,
            "health_status": health,
            "processing_ms": proc_ms,
            "pipeline_mode": "local_stream",
        }
        return metrics, alerts, clean, proc_ms
