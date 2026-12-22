"""Reproducible flash-sale traffic scenarios and event synthesis."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import random
from typing import Dict, List, Optional, Tuple
import uuid

from .schemas import DEFAULT_CATALOG, EventType, FlashSaleEvent, ProductSpec


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    label: str
    description: str
    events_per_second: int
    base_latency_ms: float
    latency_jitter_ms: float
    error_rate: float
    payment_failure_rate: float
    cart_abandon_rate: float
    view_to_click_prob: float
    click_to_cart_prob: float
    cart_to_order_prob: float
    hot_sku_bias: float
    duplicate_rate: float = 0.015
    late_event_rate: float = 0.02
    suspicious_bot_rate: float = 0.0


SCENARIOS: Dict[str, ScenarioConfig] = {
    "normal": ScenarioConfig(
        name="normal",
        label="Normal Traffic",
        description="Steady baseline storefront traffic with healthy latency and low errors.",
        events_per_second=40,
        base_latency_ms=38.0,
        latency_jitter_ms=14.0,
        error_rate=0.008,
        payment_failure_rate=0.03,
        cart_abandon_rate=0.22,
        view_to_click_prob=0.52,
        click_to_cart_prob=0.38,
        cart_to_order_prob=0.55,
        hot_sku_bias=0.35,
        duplicate_rate=0.01,
        late_event_rate=0.015,
    ),
    "moderate_spike": ScenarioConfig(
        name="moderate_spike",
        label="Moderate Traffic Spike",
        description="Early flash-sale wave causing rising RPS and mild tail latency.",
        events_per_second=140,
        base_latency_ms=72.0,
        latency_jitter_ms=34.0,
        error_rate=0.022,
        payment_failure_rate=0.06,
        cart_abandon_rate=0.28,
        view_to_click_prob=0.60,
        click_to_cart_prob=0.44,
        cart_to_order_prob=0.60,
        hot_sku_bias=0.55,
        duplicate_rate=0.018,
        late_event_rate=0.025,
    ),
    "heavy_flash_sale": ScenarioConfig(
        name="heavy_flash_sale",
        label="Heavy Flash Sale",
        description="Peak flash-sale surge with intense hot-SKU demand and elevated latency.",
        events_per_second=320,
        base_latency_ms=135.0,
        latency_jitter_ms=68.0,
        error_rate=0.048,
        payment_failure_rate=0.11,
        cart_abandon_rate=0.34,
        view_to_click_prob=0.66,
        click_to_cart_prob=0.48,
        cart_to_order_prob=0.62,
        hot_sku_bias=0.72,
        duplicate_rate=0.025,
        late_event_rate=0.035,
    ),
    "extreme_traffic": ScenarioConfig(
        name="extreme_traffic",
        label="Extreme Traffic",
        description="Saturation-level burst testing ingestion bottlenecks and P95/P99 latency.",
        events_per_second=600,
        base_latency_ms=260.0,
        latency_jitter_ms=145.0,
        error_rate=0.115,
        payment_failure_rate=0.19,
        cart_abandon_rate=0.44,
        view_to_click_prob=0.70,
        click_to_cart_prob=0.50,
        cart_to_order_prob=0.58,
        hot_sku_bias=0.82,
        duplicate_rate=0.035,
        late_event_rate=0.05,
    ),
    "payment_failure_spike": ScenarioConfig(
        name="payment_failure_spike",
        label="Payment Failure Spike",
        description="Simulated payment gateway outage triggering payment failure alerts.",
        events_per_second=180,
        base_latency_ms=180.0,
        latency_jitter_ms=95.0,
        error_rate=0.085,
        payment_failure_rate=0.52,
        cart_abandon_rate=0.40,
        view_to_click_prob=0.62,
        click_to_cart_prob=0.45,
        cart_to_order_prob=0.65,
        hot_sku_bias=0.60,
        duplicate_rate=0.02,
        late_event_rate=0.025,
    ),
    "inventory_depletion": ScenarioConfig(
        name="inventory_depletion",
        label="Inventory Depletion",
        description="High-velocity hot-SKU checkouts rapidly exhausting remaining stock.",
        events_per_second=240,
        base_latency_ms=110.0,
        latency_jitter_ms=48.0,
        error_rate=0.035,
        payment_failure_rate=0.07,
        cart_abandon_rate=0.20,
        view_to_click_prob=0.74,
        click_to_cart_prob=0.58,
        cart_to_order_prob=0.76,
        hot_sku_bias=0.90,
        duplicate_rate=0.02,
        late_event_rate=0.02,
    ),
    "suspicious_activity": ScenarioConfig(
        name="suspicious_activity",
        label="Abnormal / Bot Activity",
        description="Automated bot-like bursts hammering checkout endpoints from few users.",
        events_per_second=260,
        base_latency_ms=95.0,
        latency_jitter_ms=42.0,
        error_rate=0.065,
        payment_failure_rate=0.28,
        cart_abandon_rate=0.55,
        view_to_click_prob=0.88,
        click_to_cart_prob=0.75,
        cart_to_order_prob=0.82,
        hot_sku_bias=0.88,
        duplicate_rate=0.06,
        late_event_rate=0.03,
        suspicious_bot_rate=0.55,
    ),
}

PAYMENT_FAILURE_REASONS = [
    "GATEWAY_TIMEOUT",
    "INSUFFICIENT_FUNDS",
    "BANK_DECLINED",
    "UPI_AUTH_FAILED",
    "RATE_LIMIT_EXCEEDED",
]


class FlashSaleSimulatorEngine:
    """Stateful, reproducible event stream generator simulating user journeys."""

    def __init__(
        self,
        catalog: Optional[List[ProductSpec]] = None,
        seed: int = 42,
        user_pool_size: int = 2500,
    ) -> None:
        self.catalog = catalog or list(DEFAULT_CATALOG)
        self.rng = random.Random(seed)
        self.user_pool_size = user_pool_size
        self.hot_skus = [p for p in self.catalog if p.is_hot_sku]
        self.regular_skus = [p for p in self.catalog if not p.is_hot_sku]
        self.stock: Dict[str, int] = {p.product_id: p.initial_stock for p in self.catalog}
        self._last_events: List[FlashSaleEvent] = []

    def reset_stock(self) -> None:
        self.stock = {p.product_id: p.initial_stock for p in self.catalog}

    def _pick_product(self, cfg: ScenarioConfig) -> ProductSpec:
        if self.hot_skus and self.rng.random() < cfg.hot_sku_bias:
            return self.rng.choice(self.hot_skus)
        return self.rng.choice(self.regular_skus or self.catalog)

    def _sample_latency(self, cfg: ScenarioConfig, is_error: bool = False) -> float:
        # Log-normal-like right-skewed tail latency realistic for e-commerce APIs
        raw = self.rng.gauss(cfg.base_latency_ms, cfg.latency_jitter_ms)
        if self.rng.random() < 0.08:
            raw += cfg.base_latency_ms * self.rng.uniform(1.4, 3.2)
        if is_error:
            raw += cfg.base_latency_ms * self.rng.uniform(1.2, 2.8)
        return round(max(4.0, raw), 2)

    def _pick_user_session(self, cfg: ScenarioConfig) -> Tuple[str, str]:
        if cfg.suspicious_bot_rate > 0 and self.rng.random() < cfg.suspicious_bot_rate:
            bot_id = f"bot_{self.rng.randint(1, 12):03d}"
            return bot_id, f"sess_{bot_id}_{self.rng.randint(1, 3)}"
        uid = f"usr_{self.rng.randint(1, self.user_pool_size):05d}"
        sid = f"sess_{uid}_{self.rng.randint(100, 999)}"
        return uid, sid

    def _event_timestamp(self, cfg: ScenarioConfig, base_time: datetime) -> str:
        ts = base_time
        if self.rng.random() < cfg.late_event_rate:
            # Out-of-order late event between 2 and 25 seconds behind
            ts = ts - timedelta(seconds=self.rng.uniform(2.0, 25.0))
        return FlashSaleEvent.utc_iso(ts)

    def generate_journey(
        self,
        scenario_name: str = "normal",
        base_time: Optional[datetime] = None,
    ) -> List[FlashSaleEvent]:
        cfg = SCENARIOS.get(scenario_name, SCENARIOS["normal"])
        now = base_time or datetime.now(timezone.utc)
        uid, sid = self._pick_user_session(cfg)
        prod = self._pick_product(cfg)
        events: List[FlashSaleEvent] = []

        # Optionally emit duplicate event to validate deduplication downstream
        if self._last_events and self.rng.random() < cfg.duplicate_rate:
            dup_src = self.rng.choice(self._last_events[-20:])
            dup = FlashSaleEvent(**dup_src.to_dict())
            dup.is_duplicate = True
            events.append(dup)

        # User session heartbeat / entry
        if self.rng.random() < 0.25:
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.USER_SESSION.value,
                    status_code=200,
                    latency_ms=self._sample_latency(cfg),
                    scenario=cfg.name,
                    partition_key=sid,
                )
            )

        # 1. Product View
        err = self.rng.random() < cfg.error_rate
        events.append(
            FlashSaleEvent(
                event_id=FlashSaleEvent.new_event_id(),
                event_time=self._event_timestamp(cfg, now),
                session_id=sid,
                user_id=uid,
                product_id=prod.product_id,
                event_type=EventType.PRODUCT_VIEW.value,
                status_code=503 if err else 200,
                latency_ms=self._sample_latency(cfg, is_error=err),
                remaining_stock=self.stock[prod.product_id],
                scenario=cfg.name,
                partition_key=prod.product_id,
            )
        )
        if err:
            return self._remember(events)

        # 2. Product Click
        if self.rng.random() < cfg.view_to_click_prob:
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.PRODUCT_CLICK.value,
                    status_code=200,
                    latency_ms=self._sample_latency(cfg),
                    remaining_stock=self.stock[prod.product_id],
                    scenario=cfg.name,
                    partition_key=prod.product_id,
                )
            )
        else:
            return self._remember(events)

        # 3. Add to Cart
        if self.rng.random() < cfg.click_to_cart_prob:
            qty = 1 if self.rng.random() < 0.85 else 2
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.ADD_TO_CART.value,
                    status_code=200,
                    latency_ms=self._sample_latency(cfg),
                    quantity=qty,
                    order_amount=round(prod.flash_price * qty, 2),
                    remaining_stock=self.stock[prod.product_id],
                    scenario=cfg.name,
                    partition_key=prod.product_id,
                )
            )
        else:
            return self._remember(events)

        # 4. Checkout Abandonment vs Order Creation
        if self.rng.random() < cfg.cart_abandon_rate or self.rng.random() > cfg.cart_to_order_prob:
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.CHECKOUT_ABANDONMENT.value,
                    status_code=200,
                    latency_ms=self._sample_latency(cfg),
                    quantity=qty,
                    order_amount=round(prod.flash_price * qty, 2),
                    remaining_stock=self.stock[prod.product_id],
                    scenario=cfg.name,
                    partition_key=sid,
                )
            )
            return self._remember(events)

        # Check inventory availability
        available = self.stock[prod.product_id]
        if available <= 0:
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.STOCK_DEPLETION.value,
                    status_code=409,
                    latency_ms=self._sample_latency(cfg, is_error=True),
                    quantity=qty,
                    remaining_stock=0,
                    failure_reason="OUT_OF_STOCK",
                    scenario=cfg.name,
                    partition_key=prod.product_id,
                )
            )
            return self._remember(events)

        order_id = f"ord_{uuid.uuid4().hex[:12]}"
        amount = round(prod.flash_price * qty, 2)
        order_err = self.rng.random() < (cfg.error_rate * 0.8)
        events.append(
            FlashSaleEvent(
                event_id=FlashSaleEvent.new_event_id(),
                event_time=self._event_timestamp(cfg, now),
                session_id=sid,
                user_id=uid,
                product_id=prod.product_id,
                event_type=EventType.ORDER_CREATED.value,
                status_code=500 if order_err else 201,
                latency_ms=self._sample_latency(cfg, is_error=order_err),
                order_id=order_id,
                quantity=qty,
                order_amount=amount,
                remaining_stock=available,
                scenario=cfg.name,
                partition_key=prod.product_id,
            )
        )
        if order_err:
            return self._remember(events)

        # 5. Payment Outcome
        pay_failed = self.rng.random() < cfg.payment_failure_rate
        if pay_failed:
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.PAYMENT_FAILURE.value,
                    status_code=502,
                    latency_ms=self._sample_latency(cfg, is_error=True),
                    order_id=order_id,
                    quantity=qty,
                    order_amount=amount,
                    remaining_stock=available,
                    failure_reason=self.rng.choice(PAYMENT_FAILURE_REASONS),
                    scenario=cfg.name,
                    partition_key=prod.product_id,
                )
            )
        else:
            # Successful payment decrements stock and emits inventory_update
            new_stock = max(0, available - qty)
            self.stock[prod.product_id] = new_stock
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.PAYMENT_SUCCESS.value,
                    status_code=200,
                    latency_ms=self._sample_latency(cfg),
                    order_id=order_id,
                    quantity=qty,
                    order_amount=amount,
                    remaining_stock=new_stock,
                    scenario=cfg.name,
                    partition_key=prod.product_id,
                )
            )
            events.append(
                FlashSaleEvent(
                    event_id=FlashSaleEvent.new_event_id(),
                    event_time=self._event_timestamp(cfg, now),
                    session_id=sid,
                    user_id=uid,
                    product_id=prod.product_id,
                    event_type=EventType.INVENTORY_UPDATE.value,
                    status_code=200,
                    latency_ms=round(self.rng.uniform(4.0, 22.0), 2),
                    order_id=order_id,
                    quantity=qty,
                    remaining_stock=new_stock,
                    scenario=cfg.name,
                    partition_key=prod.product_id,
                )
            )
            if new_stock == 0:
                events.append(
                    FlashSaleEvent(
                        event_id=FlashSaleEvent.new_event_id(),
                        event_time=self._event_timestamp(cfg, now),
                        session_id=sid,
                        user_id=uid,
                        product_id=prod.product_id,
                        event_type=EventType.STOCK_DEPLETION.value,
                        status_code=200,
                        latency_ms=round(self.rng.uniform(5.0, 15.0), 2),
                        remaining_stock=0,
                        failure_reason="STOCK_EXHAUSTED",
                        scenario=cfg.name,
                        partition_key=prod.product_id,
                    )
                )

        return self._remember(events)

    def _remember(self, events: List[FlashSaleEvent]) -> List[FlashSaleEvent]:
        self._last_events.extend(events)
        if len(self._last_events) > 200:
            self._last_events = self._last_events[-200:]
        return events

    def generate_batch(
        self,
        scenario_name: str,
        target_events: int,
        base_time: Optional[datetime] = None,
    ) -> List[FlashSaleEvent]:
        out: List[FlashSaleEvent] = []
        ts = base_time or datetime.now(timezone.utc)
        while len(out) < target_events:
            out.extend(self.generate_journey(scenario_name, base_time=ts))
        return out[:target_events]
