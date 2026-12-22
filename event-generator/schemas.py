"""Canonical event schema, product catalog, and Pydantic models."""
from __future__ import annotations

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional
import uuid


class EventType(str, Enum):
    PRODUCT_VIEW = "product_view"
    PRODUCT_CLICK = "product_click"
    ADD_TO_CART = "add_to_cart"
    ORDER_CREATED = "order_created"
    PAYMENT_SUCCESS = "payment_success"
    PAYMENT_FAILURE = "payment_failure"
    INVENTORY_UPDATE = "inventory_update"
    USER_SESSION = "user_session"
    CHECKOUT_ABANDONMENT = "checkout_abandonment"
    STOCK_DEPLETION = "stock_depletion"


@dataclass(frozen=True)
class ProductSpec:
    product_id: str
    name: str
    category: str
    base_price: float
    flash_price: float
    initial_stock: int
    is_hot_sku: bool = False


DEFAULT_CATALOG: List[ProductSpec] = [
    ProductSpec("SKU-101", "Apex Pro 5G Smartphone", "Smartphones", 64999.0, 42999.0, 120, is_hot_sku=True),
    ProductSpec("SKU-102", "AeroBuds ANC Wireless", "Audio", 8999.0, 3499.0, 350, is_hot_sku=True),
    ProductSpec("SKU-103", "ChronoX Smart Watch S4", "Wearables", 19999.0, 11999.0, 200, is_hot_sku=False),
    ProductSpec("SKU-104", "NovaBook Air 14 Laptop", "Laptops", 89999.0, 62999.0, 65, is_hot_sku=True),
    ProductSpec("SKU-105", "PulseFit Mechanical Keyboard", "Peripherals", 6499.0, 3799.0, 260, is_hot_sku=False),
    ProductSpec("SKU-106", "Lumina 4K 27-inch Monitor", "Monitors", 32999.0, 21499.0, 90, is_hot_sku=False),
    ProductSpec("SKU-107", "VoltCharge 100W GaN Adapter", "Accessories", 3999.0, 1799.0, 500, is_hot_sku=False),
    ProductSpec("SKU-108", "SonicBar Mini Soundbar", "Audio", 14999.0, 7999.0, 150, is_hot_sku=False),
]

CATALOG_MAP: Dict[str, ProductSpec] = {p.product_id: p for p in DEFAULT_CATALOG}


@dataclass
class FlashSaleEvent:
    event_id: str
    event_time: str
    session_id: str
    user_id: str
    product_id: str
    event_type: str
    status_code: int
    latency_ms: float
    order_id: Optional[str] = None
    quantity: int = 1
    order_amount: float = 0.0
    remaining_stock: Optional[int] = None
    failure_reason: Optional[str] = None
    scenario: str = "normal"
    partition_key: Optional[str] = None
    is_duplicate: bool = False

    def to_dict(self) -> Dict:
        return asdict(self)

    @staticmethod
    def new_event_id() -> str:
        return f"evt_{uuid.uuid4().hex[:16]}"

    @staticmethod
    def utc_iso(ts: Optional[datetime] = None) -> str:
        dt = ts or datetime.now(timezone.utc)
        return dt.isoformat()
