"""Automated unit and API integration tests for Flash Sale Survival, Monitoring & Analytics."""
from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "backend") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "backend"))

from streaming.aggregations import (  # noqa: E402
    RollingZScoreDetector,
    classify_health,
    compute_aov,
    compute_cart_abandonment_rate,
    compute_conversion_rate,
    compute_eps,
    compute_error_rate,
    compute_inventory_depletion_rate,
    compute_payment_success_rate,
    percentile,
)
from app.main import app  # noqa: E402


def test_metric_formulas():
    assert compute_eps(500, 10.0) == 50.0
    assert compute_conversion_rate(25, 500) == 5.0
    assert compute_payment_success_rate(90, 100) == 90.0
    assert compute_aov(250000.0, 10) == 25000.0
    assert compute_cart_abandonment_rate(30, 100) == 30.0
    assert compute_error_rate(5, 200) == 2.5
    assert compute_inventory_depletion_rate(100, 40, 2.0) == 30.0
    assert percentile([10, 20, 30, 40, 50], 50) == 30.0
    assert percentile([10, 20, 30, 40, 100], 95) == 88.0


def test_z_score_spike_detector():
    det = RollingZScoreDetector(window_size=8, threshold=2.5, min_samples=4)
    for v in [40.0, 42.0, 39.0, 41.0, 40.5]:
        _, spike, _ = det.evaluate(v)
        assert not spike
    z, spike, baseline = det.evaluate(160.0)
    assert spike is True
    assert z >= 2.5
    assert 38.0 <= baseline <= 43.0


def test_health_classifier():
    assert classify_health(0.5, 45.0, 97.0, False) == "HEALTHY"
    assert classify_health(4.0, 120.0, 94.0, False) == "DEGRADED"
    assert classify_health(0.5, 50.0, 98.0, True) == "DEGRADED"
    assert classify_health(9.5, 120.0, 95.0, False) == "CRITICAL"
    assert classify_health(1.0, 400.0, 95.0, False) == "CRITICAL"
    assert classify_health(1.0, 50.0, 60.0, False) == "CRITICAL"


def test_api_endpoints_end_to_end():
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
        assert r.json()["database_connected"] is True

        m = client.get("/metrics")
        assert m.status_code == 200
        data = m.json()
        assert data["total_events"] > 0
        assert data["active_users"] > 0

        t = client.get("/traffic?limit=20")
        assert t.status_code == 200
        assert len(t.json()["windows"]) > 0

        inv = client.get("/inventory")
        assert inv.status_code == 200
        assert len(inv.json()["items"]) == 8

        an = client.get("/analytics")
        assert an.status_code == 200
        assert len(an.json()["funnel"]) == 5

        sim = client.post(
            "/simulate/batch",
            json={"scenario": "payment_failure_spike", "windows": 2, "events_per_window": 60},
        )
        assert sim.status_code == 200
        assert sim.json()["windows_added"] == 2

        al = client.get("/alerts")
        assert al.status_code == 200
        assert isinstance(al.json()["alerts"], list)
