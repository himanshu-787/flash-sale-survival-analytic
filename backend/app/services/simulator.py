"""Live database initialization, catalog seeding, and simulation controller."""
from __future__ import annotations

import importlib
import sys
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ..config import REPO_ROOT, settings
from ..database import SessionLocal
from ..models import (
    AggregatedMetric,
    Alert,
    EventRecord,
    Inventory,
    OrderRecord,
    PaymentRecord,
    Product,
)

# Ensure repo root is importable for shared streaming & event-generator modules
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# event-generator has a hyphen, so load via importlib
def _load_event_gen_modules():
    import importlib.util

    def _load(mod_name: str, file_path: Path):
        if mod_name in sys.modules:
            return sys.modules[mod_name]
        spec = importlib.util.spec_from_file_location(mod_name, str(file_path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[mod_name] = mod
        spec.loader.exec_module(mod)
        return mod

    pkg_dir = REPO_ROOT / "event-generator"
    if "event_generator_pkg" not in sys.modules:
        pkg_spec = importlib.util.spec_from_file_location(
            "event_generator_pkg",
            str(pkg_dir / "__init__.py"),
            submodule_search_locations=[str(pkg_dir)],
        )
        pkg_mod = importlib.util.module_from_spec(pkg_spec)
        sys.modules["event_generator_pkg"] = pkg_mod
        pkg_spec.loader.exec_module(pkg_mod)
    schemas_mod = _load("event_generator_pkg.schemas", pkg_dir / "schemas.py")
    scenarios_mod = _load("event_generator_pkg.scenarios", pkg_dir / "scenarios.py")
    return schemas_mod, scenarios_mod


schemas_mod, scenarios_mod = _load_event_gen_modules()
DEFAULT_CATALOG = schemas_mod.DEFAULT_CATALOG
SCENARIOS = scenarios_mod.SCENARIOS
FlashSaleSimulatorEngine = scenarios_mod.FlashSaleSimulatorEngine

from streaming.local_stream_engine import LocalWindowStreamProcessor  # noqa: E402


def seed_catalog(db: Session) -> None:
    now_iso = datetime.now(timezone.utc).isoformat()
    for p in DEFAULT_CATALOG:
        existing = db.get(Product, p.product_id)
        if not existing:
            db.add(
                Product(
                    product_id=p.product_id,
                    name=p.name,
                    category=p.category,
                    base_price=p.base_price,
                    flash_price=p.flash_price,
                    initial_stock=p.initial_stock,
                    is_hot_sku=p.is_hot_sku,
                )
            )
        inv = db.get(Inventory, p.product_id)
        if not inv:
            db.add(
                Inventory(
                    product_id=p.product_id,
                    current_stock=p.initial_stock,
                    reserved_stock=0,
                    units_sold=0,
                    depletion_rate=0.0,
                    status="HEALTHY",
                    last_updated=now_iso,
                )
            )
    db.commit()


class SimulationController:
    """Thread-safe controller executing reproducible windows through LocalWindowStreamProcessor."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self.engine = FlashSaleSimulatorEngine(seed=42)
        self.processor = LocalWindowStreamProcessor(
            window_seconds=10,
            watermark_seconds=15,
            parquet_dir=settings.PARQUET_OUTPUT_PATH,
        )
        self.running: bool = False
        self.active_scenario: str = "normal"
        self.rate_eps: int = SCENARIOS["normal"].events_per_second
        self.started_at: Optional[datetime] = None
        self.windows_processed: int = 0
        self.total_events_emitted: int = 0
        self._sim_clock: datetime = datetime.now(timezone.utc)
        self._last_low_stock_alert_skus: set = set()

    def _persist_window(
        self,
        db: Session,
        metrics: Dict,
        alerts: List,
        clean_events: List[Dict],
    ) -> None:
        db.add(AggregatedMetric(**metrics))

        # Store raw events (capped per window only if huge? No, store all for accurate SQL analytics)
        for e in clean_events:
            if db.get(EventRecord, e["event_id"]) is None:
                db.add(
                    EventRecord(
                        event_id=e["event_id"],
                        event_time=e["event_time"],
                        session_id=e["session_id"],
                        user_id=e["user_id"],
                        product_id=e["product_id"],
                        event_type=e["event_type"],
                        status_code=int(e.get("status_code", 200)),
                        latency_ms=float(e.get("latency_ms", 0.0)),
                        order_id=e.get("order_id"),
                        quantity=int(e.get("quantity", 1)),
                        order_amount=float(e.get("order_amount", 0.0)),
                        failure_reason=e.get("failure_reason"),
                        scenario=e.get("scenario", "normal"),
                    )
                )
            etype = e["event_type"]
            oid = e.get("order_id")
            if etype == "order_created" and oid and db.get(OrderRecord, oid) is None:
                db.add(
                    OrderRecord(
                        order_id=oid,
                        user_id=e["user_id"],
                        session_id=e["session_id"],
                        product_id=e["product_id"],
                        quantity=int(e.get("quantity", 1)),
                        amount=float(e.get("order_amount", 0.0)),
                        status="CREATED" if int(e.get("status_code", 201)) < 400 else "FAILED",
                        created_at=e["event_time"],
                    )
                )
            elif etype in ("payment_success", "payment_failure") and oid:
                pid = f"pay_{uuid.uuid4().hex[:12]}"
                status = "SUCCESS" if etype == "payment_success" else "FAILURE"
                db.add(
                    PaymentRecord(
                        payment_id=pid,
                        order_id=oid,
                        user_id=e["user_id"],
                        amount=float(e.get("order_amount", 0.0)),
                        status=status,
                        latency_ms=float(e.get("latency_ms", 0.0)),
                        failure_reason=e.get("failure_reason"),
                        attempted_at=e["event_time"],
                    )
                )
                ord_row = db.get(OrderRecord, oid)
                if ord_row:
                    ord_row.status = "PAID" if status == "SUCCESS" else "FAILED"

        # Update inventory from engine's authoritative stock
        elapsed_min = max((self.windows_processed * self.processor.window_seconds) / 60.0, 1.0 / 6.0)
        now_iso = metrics["window_end"]
        for p in DEFAULT_CATALOG:
            inv = db.get(Inventory, p.product_id)
            if not inv:
                continue
            cur = self.engine.stock[p.product_id]
            sold = max(0, p.initial_stock - cur)
            inv.current_stock = cur
            inv.units_sold = sold
            inv.depletion_rate = round(sold / elapsed_min, 2)
            pct_left = (cur / max(p.initial_stock, 1)) * 100.0
            if cur == 0:
                inv.status = "DEPLETED"
            elif pct_left < 20.0:
                inv.status = "CRITICAL"
            elif pct_left < 45.0:
                inv.status = "LOW"
            else:
                inv.status = "HEALTHY"
            inv.last_updated = now_iso

        for alt in alerts:
            if alt.alert_type == "INVENTORY_LOW":
                key = (alt.product_id, alt.severity)
                if key in self._last_low_stock_alert_skus:
                    continue
                self._last_low_stock_alert_skus.add(key)
            db.add(Alert(**alt.to_dict()))

        db.commit()

    def run_windows(
        self,
        scenario: str,
        windows: int = 1,
        events_per_window: Optional[int] = None,
    ) -> List[Dict]:
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario}")
        cfg = SCENARIOS[scenario]
        batch_size = events_per_window or max(20, cfg.events_per_second)
        initial_map = {p.product_id: p.initial_stock for p in DEFAULT_CATALOG}
        results: List[Dict] = []

        with self._lock:
            self.active_scenario = scenario
            self.rate_eps = batch_size
            db = SessionLocal()
            try:
                seed_catalog(db)
                for _ in range(windows):
                    w_start = self._sim_clock
                    w_end = w_start + timedelta(seconds=self.processor.window_seconds)
                    self._sim_clock = w_end
                    raw_objs = self.engine.generate_batch(scenario, batch_size, base_time=w_start)
                    raw_dicts = [e.to_dict() for e in raw_objs]
                    metrics, alerts, clean, _ = self.processor.process_window(
                        raw_events=raw_dicts,
                        window_start=w_start,
                        window_end=w_end,
                        scenario=scenario,
                        initial_stock_map=initial_map,
                        current_stock_map=self.engine.stock,
                    )
                    self.windows_processed += 1
                    self.total_events_emitted += len(raw_dicts)
                    self._persist_window(db, metrics, alerts, clean)
                    results.append(metrics)
            finally:
                db.close()
        return results

    def seed_initial_demo_data(self) -> None:
        """Populate a realistic, reproducible multi-scenario baseline sequence if DB is empty."""
        db = SessionLocal()
        try:
            seed_catalog(db)
            if db.query(AggregatedMetric).count() > 0:
                return
        finally:
            db.close()

        self.run_windows("normal", windows=5, events_per_window=45)
        self.run_windows("moderate_spike", windows=3, events_per_window=120)
        self.run_windows("heavy_flash_sale", windows=3, events_per_window=220)
        self.run_windows("payment_failure_spike", windows=2, events_per_window=150)
        self.run_windows("normal", windows=2, events_per_window=50)

    def start_background(self, scenario: str, rate_eps: Optional[int] = None, interval_sec: int = 3) -> None:
        if scenario not in SCENARIOS:
            raise ValueError(f"Unknown scenario: {scenario}")
        self.stop_background()
        self._stop_event.clear()
        self.active_scenario = scenario
        self.rate_eps = rate_eps or SCENARIOS[scenario].events_per_second
        self.started_at = datetime.now(timezone.utc)
        self.running = True

        def _loop():
            while not self._stop_event.is_set():
                try:
                    self.run_windows(self.active_scenario, windows=1, events_per_window=self.rate_eps)
                except Exception:
                    pass
                self._stop_event.wait(interval_sec)
            self.running = False

        self._thread = threading.Thread(target=_loop, daemon=True)
        self._thread.start()

    def stop_background(self) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        self.running = False

    def reset_all(self) -> None:
        self.stop_background()
        with self._lock:
            self.engine.reset_stock()
            self.processor.reset()
            self.windows_processed = 0
            self.total_events_emitted = 0
            self._last_low_stock_alert_skus.clear()
            self._sim_clock = datetime.now(timezone.utc)
            db = SessionLocal()
            try:
                db.query(Alert).delete()
                db.query(AggregatedMetric).delete()
                db.query(PaymentRecord).delete()
                db.query(OrderRecord).delete()
                db.query(EventRecord).delete()
                db.commit()
                seed_catalog(db)
                now_iso = datetime.now(timezone.utc).isoformat()
                for p in DEFAULT_CATALOG:
                    inv = db.get(Inventory, p.product_id)
                    if inv:
                        inv.current_stock = p.initial_stock
                        inv.units_sold = 0
                        inv.depletion_rate = 0.0
                        inv.status = "HEALTHY"
                        inv.last_updated = now_iso
                db.commit()
            finally:
                db.close()

    def status(self) -> Dict:
        return {
            "running": self.running,
            "active_scenario": self.active_scenario,
            "rate_eps": self.rate_eps,
            "windows_processed": self.windows_processed,
            "total_events_emitted": self.total_events_emitted,
            "duplicates_dropped": self.processor.duplicates_dropped,
            "late_events_dropped": self.processor.late_events_dropped,
            "pipeline_mode": "local_stream",
            "kafka_configured": bool(settings.KAFKA_BOOTSTRAP_SERVERS),
            "available_scenarios": [
                {
                    "name": c.name,
                    "label": c.label,
                    "description": c.description,
                    "default_eps": c.events_per_second,
                }
                for c in SCENARIOS.values()
            ],
        }


controller = SimulationController()
