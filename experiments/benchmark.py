"""Reproducible experimental benchmark suite for E1-E6, Batch vs Streaming, and Partition Scaling.

All results written to experiments/results/ are genuinely measured from execution on the local host.
"""
from __future__ import annotations

import concurrent.futures
import csv
import importlib.util
import json
import os
import platform
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Dict, List

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


def _load_event_gen():
    pkg_dir = REPO_ROOT / "event-generator"
    pkg_spec = importlib.util.spec_from_file_location(
        "event_generator_pkg",
        str(pkg_dir / "__init__.py"),
        submodule_search_locations=[str(pkg_dir)],
    )
    pkg_mod = importlib.util.module_from_spec(pkg_spec)
    sys.modules["event_generator_pkg"] = pkg_mod
    pkg_spec.loader.exec_module(pkg_mod)

    def _sub(name, file_path):
        spec = importlib.util.spec_from_file_location(name, str(file_path))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
        return mod

    schemas = _sub("event_generator_pkg.schemas", pkg_dir / "schemas.py")
    scenarios = _sub("event_generator_pkg.scenarios", pkg_dir / "scenarios.py")
    return schemas, scenarios


schemas_mod, scenarios_mod = _load_event_gen()
DEFAULT_CATALOG = schemas_mod.DEFAULT_CATALOG
SCENARIOS = scenarios_mod.SCENARIOS
FlashSaleSimulatorEngine = scenarios_mod.FlashSaleSimulatorEngine

from streaming.local_stream_engine import LocalWindowStreamProcessor  # noqa: E402
from streaming.aggregations import percentile  # noqa: E402

RESULTS_DIR = REPO_ROOT / "experiments" / "results"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def run_scenario_experiments() -> List[Dict]:
    experiments = [
        ("E1", "normal", 10, 400),
        ("E2", "moderate_spike", 10, 1400),
        ("E3", "heavy_flash_sale", 10, 3200),
        ("E4", "extreme_traffic", 10, 6000),
        ("E5", "payment_failure_spike", 10, 1800),
        ("E6", "inventory_depletion", 10, 2400),
    ]
    summary_rows: List[Dict] = []
    all_windows: List[Dict] = []
    initial_map = {p.product_id: p.initial_stock for p in DEFAULT_CATALOG}

    for exp_id, scenario, num_windows, events_per_window in experiments:
        engine = FlashSaleSimulatorEngine(seed=100 + int(exp_id[1:]))
        parquet_tmp = RESULTS_DIR / f"parquet_{exp_id}"
        processor = LocalWindowStreamProcessor(window_seconds=10, watermark_seconds=15, parquet_dir=str(parquet_tmp))

        # Seed baseline normal windows so Z-score spike detector has a fair baseline
        base_clock = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)
        if scenario != "normal":
            for b in range(4):
                raw_b = [e.to_dict() for e in engine.generate_batch("normal", 400, base_time=base_clock)]
                processor.process_window(
                    raw_b,
                    base_clock,
                    base_clock + timedelta(seconds=10),
                    "normal",
                    initial_map,
                    engine.stock,
                )
                base_clock += timedelta(seconds=10)

        generated = 0
        processed = 0
        proc_times: List[float] = []
        lat_avgs: List[float] = []
        p95s: List[float] = []
        p99s: List[float] = []
        err_rates: List[float] = []
        pay_rates: List[float] = []
        conv_rates: List[float] = []
        abandon_rates: List[float] = []
        aovs: List[float] = []
        revenues: List[float] = []
        z_max = 0.0
        total_alerts = 0
        alert_types: Dict[str, int] = {}

        t_exp_start = time.perf_counter()
        for w in range(num_windows):
            w_start = base_clock
            w_end = w_start + timedelta(seconds=10)
            base_clock = w_end
            raw_objs = engine.generate_batch(scenario, events_per_window, base_time=w_start)
            raw_dicts = [e.to_dict() for e in raw_objs]
            generated += len(raw_dicts)

            metrics, alerts, _, proc_ms = processor.process_window(
                raw_dicts, w_start, w_end, scenario, initial_map, engine.stock
            )
            processed += metrics["total_events"]
            proc_times.append(proc_ms)
            lat_avgs.append(metrics["avg_latency_ms"])
            p95s.append(metrics["p95_latency_ms"])
            p99s.append(metrics["p99_latency_ms"])
            err_rates.append(metrics["error_rate_pct"])
            pay_rates.append(metrics["payment_success_pct"])
            conv_rates.append(metrics["conversion_rate_pct"])
            abandon_rates.append(metrics["abandonment_pct"])
            if metrics["avg_order_value"] > 0:
                aovs.append(metrics["avg_order_value"])
            revenues.append(metrics["revenue"])
            z_max = max(z_max, metrics["z_score"])
            total_alerts += len(alerts)
            for a in alerts:
                alert_types[a.alert_type] = alert_types.get(a.alert_type, 0) + 1

            row_w = {"experiment_id": exp_id, "window_idx": w + 1, **metrics}
            all_windows.append(row_w)

        elapsed_s = max(1e-6, time.perf_counter() - t_exp_start)
        total_stock_initial = sum(p.initial_stock for p in DEFAULT_CATALOG)
        total_stock_left = sum(engine.stock.values())
        units_sold = total_stock_initial - total_stock_left
        depleted_skus = sum(1 for v in engine.stock.values() if v == 0)

        summary = {
            "experiment_id": exp_id,
            "scenario": scenario,
            "label": SCENARIOS[scenario].label,
            "windows": num_windows,
            "events_generated": generated,
            "events_processed": processed,
            "duplicates_dropped": processor.duplicates_dropped,
            "late_events_dropped": processor.late_events_dropped,
            "events_lost_or_filtered": generated - processed,
            "wall_time_s": round(elapsed_s, 3),
            "engine_throughput_eps": round(processed / elapsed_s, 1),
            "simulated_eps": round(events_per_window / 10.0, 1),
            "avg_proc_ms": round(sum(proc_times) / len(proc_times), 2),
            "p95_proc_ms": percentile(proc_times, 95),
            "avg_api_latency_ms": round(sum(lat_avgs) / len(lat_avgs), 2),
            "p95_api_latency_ms": round(sum(p95s) / len(p95s), 2),
            "p99_api_latency_ms": round(sum(p99s) / len(p99s), 2),
            "error_rate_pct": round(sum(err_rates) / len(err_rates), 2),
            "payment_success_pct": round(sum(pay_rates) / len(pay_rates), 2),
            "conversion_rate_pct": round(sum(conv_rates) / len(conv_rates), 2),
            "abandonment_pct": round(sum(abandon_rates) / len(abandon_rates), 2),
            "avg_order_value": round(sum(aovs) / len(aovs), 2) if aovs else 0.0,
            "total_revenue": round(sum(revenues), 2),
            "units_sold": units_sold,
            "remaining_stock": total_stock_left,
            "depleted_skus": depleted_skus,
            "max_z_score": round(z_max, 2),
            "total_alerts": total_alerts,
            "alert_breakdown": json.dumps(alert_types),
        }
        summary_rows.append(summary)
        print(
            f"[{exp_id}] {scenario:22s} gen={generated:6d} proc={processed:6d} "
            f"tput={summary['engine_throughput_eps']:8.1f} eps "
            f"p95={summary['p95_api_latency_ms']:6.1f}ms err={summary['error_rate_pct']:5.2f}% "
            f"pay_ok={summary['payment_success_pct']:5.2f}% alerts={total_alerts}"
        )

    # Save CSVs
    with open(RESULTS_DIR / "experiments_summary.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    with open(RESULTS_DIR / "experiments_windows.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(all_windows[0].keys()))
        w.writeheader()
        w.writerows(all_windows)

    return summary_rows


def run_batch_vs_streaming_benchmark() -> List[Dict]:
    """Compare end-to-end processing latency & throughput: full-batch Pandas vs windowed streaming."""
    sizes = [1000, 5000, 15000, 30000]
    rows: List[Dict] = []
    initial_map = {p.product_id: p.initial_stock for p in DEFAULT_CATALOG}

    for n in sizes:
        engine = FlashSaleSimulatorEngine(seed=77)
        raw = [e.to_dict() for e in engine.generate_batch("heavy_flash_sale", n)]

        # 1. Batch processing (wait for full dataset, convert to DataFrame, aggregate once)
        t0 = time.perf_counter()
        df = pd.DataFrame(raw).drop_duplicates(subset=["event_id"])
        _ = {
            "count": len(df),
            "avg_lat": float(df["latency_ms"].mean()),
            "p95_lat": float(df["latency_ms"].quantile(0.95)),
            "err_pct": float((df["status_code"] >= 400).mean() * 100.0),
        }
        batch_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        batch_eps = round(n / max(batch_ms / 1000.0, 1e-6), 1)

        # 2. Micro-batch windowed streaming (chunks of 500 events)
        chunk_size = 500
        proc = LocalWindowStreamProcessor(window_seconds=10, watermark_seconds=15, parquet_dir=None)
        base = datetime(2026, 12, 20, 14, 0, 0, tzinfo=timezone.utc)
        t1 = time.perf_counter()
        first_result_ms = None
        for idx in range(0, len(raw), chunk_size):
            chunk = raw[idx : idx + chunk_size]
            proc.process_window(chunk, base, base + timedelta(seconds=10), "heavy_flash_sale", initial_map, engine.stock)
            if first_result_ms is None:
                first_result_ms = round((time.perf_counter() - t1) * 1000.0, 2)
            base += timedelta(seconds=10)
        stream_total_ms = round((time.perf_counter() - t1) * 1000.0, 2)
        stream_eps = round(n / max(stream_total_ms / 1000.0, 1e-6), 1)

        rows.append({
            "dataset_events": n,
            "batch_total_ms": batch_ms,
            "batch_time_to_first_insight_ms": batch_ms,
            "batch_throughput_eps": batch_eps,
            "stream_total_ms": stream_total_ms,
            "stream_time_to_first_insight_ms": first_result_ms,
            "stream_throughput_eps": stream_eps,
        })
        print(
            f"[BATCH vs STREAM] n={n:5d} batch={batch_ms:6.1f}ms "
            f"stream_first={first_result_ms:5.1f}ms stream_total={stream_total_ms:6.1f}ms"
        )

    with open(RESULTS_DIR / "batch_vs_streaming.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def run_partition_scaling_benchmark() -> List[Dict]:
    """Measure parallel throughput across 1, 2, and 4 logical topic partitions using worker threads."""
    total_events = 24000
    engine = FlashSaleSimulatorEngine(seed=99)
    raw = [e.to_dict() for e in engine.generate_batch("extreme_traffic", total_events)]
    initial_map = {p.product_id: p.initial_stock for p in DEFAULT_CATALOG}
    rows: List[Dict] = []

    def _process_partition(events_slice: List[Dict]) -> float:
        p = LocalWindowStreamProcessor(window_seconds=10, watermark_seconds=15, parquet_dir=None)
        base = datetime(2026, 12, 20, 15, 0, 0, tzinfo=timezone.utc)
        t0 = time.perf_counter()
        p.process_window(events_slice, base, base + timedelta(seconds=10), "extreme_traffic", initial_map, engine.stock)
        return (time.perf_counter() - t0) * 1000.0

    for num_partitions in [1, 2, 4]:
        buckets: List[List[Dict]] = [[] for _ in range(num_partitions)]
        for e in raw:
            key = e.get("partition_key") or e.get("product_id") or "default"
            buckets[hash(key) % num_partitions].append(e)

        t_start = time.perf_counter()
        with concurrent.futures.ThreadPoolExecutor(max_workers=num_partitions) as ex:
            part_times = list(ex.map(_process_partition, buckets))
        wall_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        eps = round(total_events / max(wall_ms / 1000.0, 1e-6), 1)
        rows.append({
            "partitions": num_partitions,
            "total_events": total_events,
            "wall_time_ms": wall_ms,
            "max_partition_ms": round(max(part_times), 2),
            "throughput_eps": eps,
            "speedup_vs_1p": 1.0,
        })
        print(f"[PARTITIONS={num_partitions}] wall={wall_ms:6.1f}ms tput={eps:8.1f} eps")

    base_time = rows[0]["wall_time_ms"]
    for r in rows:
        r["speedup_vs_1p"] = round(base_time / max(r["wall_time_ms"], 1e-6), 2)

    with open(RESULTS_DIR / "partition_scaling.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return rows


def main() -> None:
    meta = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
        "cpu_count": os.cpu_count(),
        "execution_mode": "local_stream_engine (Python 3.11 + Pandas + PyArrow Parquet)",
        "note": (
            "Measured directly on local hardware. Kafka/Spark Docker containers were not running "
            "during this automated benchmark run; docker-compose.yml provides full KRaft Kafka + "
            "Spark 3.5.3 + PostgreSQL 16 execution."
        ),
    }
    print("=== Running E1-E6 Flash Sale Experiments ===")
    summary = run_scenario_experiments()
    print("=== Running Batch vs Streaming Comparison ===")
    bvs = run_batch_vs_streaming_benchmark()
    print("=== Running Partition Scaling Benchmark ===")
    parts = run_partition_scaling_benchmark()

    with open(RESULTS_DIR / "benchmark_metadata.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "metadata": meta,
                "experiments": summary,
                "batch_vs_streaming": bvs,
                "partition_scaling": parts,
            },
            fh,
            indent=2,
        )
    print(f"All benchmark results saved to {RESULTS_DIR}")


if __name__ == "__main__":
    main()
