"""Generate publication-quality Matplotlib PDF/PNG charts from genuine benchmark CSVs."""
from __future__ import annotations

import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "experiments" / "results"
OUT_DIR = REPO_ROOT / "docs" / "report" / "figures"
OUT_DIR.mkdir(parents=True, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 9,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
    "figure.dpi": 180,
})


def save(fig, stem: str) -> None:
    fig.tight_layout()
    fig.savefig(OUT_DIR / f"{stem}.pdf", bbox_inches="tight")
    fig.savefig(OUT_DIR / f"{stem}.png", bbox_inches="tight")
    plt.close(fig)
    print(f"Saved {stem}.pdf / .png")


def main() -> None:
    summary = pd.read_csv(RESULTS_DIR / "experiments_summary.csv")
    windows = pd.read_csv(RESULTS_DIR / "experiments_windows.csv")
    bvs = pd.read_csv(RESULTS_DIR / "batch_vs_streaming.csv")
    parts = pd.read_csv(RESULTS_DIR / "partition_scaling.csv")

    labels = [f"{r.experiment_id}\n{r.label.replace(' ', chr(10))}" for r in summary.itertuples()]
    short_labels = [r.experiment_id for r in summary.itertuples()]
    x = np.arange(len(summary))

    # 1. Throughput & Simulated EPS across E1-E6
    fig, ax1 = plt.subplots(figsize=(7.6, 3.5))
    bars = ax1.bar(x - 0.18, summary["engine_throughput_eps"], width=0.35, color="#2563eb", label="Engine Throughput (EPS)")
    ax1.set_ylabel("Measured Engine Throughput (events/sec)", color="#1e40af")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=7.5)
    ax1.set_ylim(0, summary["engine_throughput_eps"].max() * 1.25)
    for b in bars:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 600, f"{int(b.get_height()):,}", ha="center", fontsize=6.5)

    ax2 = ax1.twinx()
    ax2.plot(x + 0.18, summary["simulated_eps"], color="#dc2626", marker="o", linewidth=2, label="Workload Arrival Rate (EPS)")
    ax2.set_ylabel("Simulated Workload Rate (events/sec)", color="#991b1b")
    ax2.set_ylim(0, summary["simulated_eps"].max() * 1.25)
    ax2.grid(False)
    ax1.set_title("Experiment E1–E6: Measured Processing Throughput vs. Simulated Workload Rate")
    lines1, lab1 = ax1.get_legend_handles_labels()
    lines2, lab2 = ax2.get_legend_handles_labels()
    ax1.legend(lines1 + lines2, lab1 + lab2, loc="upper right", fontsize=7.5)
    save(fig, "exp_throughput")

    # 2. Latency Profile (Avg, P95, P99) across E1-E6
    fig, ax = plt.subplots(figsize=(7.4, 3.4))
    w = 0.25
    ax.bar(x - w, summary["avg_api_latency_ms"], width=w, color="#10b981", label="Avg Latency (ms)")
    ax.bar(x, summary["p95_api_latency_ms"], width=w, color="#f59e0b", label="P95 Latency (ms)")
    ax.bar(x + w, summary["p99_api_latency_ms"], width=w, color="#ef4444", label="P99 Latency (ms)")
    ax.axhline(220, color="#b91c1c", linestyle=":", linewidth=1.2, label="P95 Alert Threshold (220 ms)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.5)
    ax.set_ylabel("Simulated Endpoint Latency (ms)")
    ax.set_title("Experiment E1–E6: Average, P95, and P99 Tail Latency Under Flash-Sale Load")
    ax.legend(fontsize=7.5, ncol=2)
    save(fig, "exp_latency")

    # 3. Payment Success Rate, Error Rate & Alerts
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.3))
    ax1.bar(x - 0.17, summary["payment_success_pct"], width=0.34, color="#059669", label="Payment Success %")
    ax1.bar(x + 0.17, summary["error_rate_pct"], width=0.34, color="#dc2626", label="Error Rate %")
    ax1.axhline(85, color="#991b1b", linestyle="--", linewidth=1, label="Payment Alert (85%)")
    ax1.set_xticks(x)
    ax1.set_xticklabels(short_labels)
    ax1.set_ylim(0, 108)
    ax1.set_ylabel("Percentage (%)")
    ax1.set_title("Payment Success vs. Error Rate")
    ax1.legend(fontsize=7)

    ab = ax2.bar(x, summary["total_alerts"], color="#7c3aed", width=0.52)
    ax2.set_xticks(x)
    ax2.set_xticklabels(short_labels)
    ax2.set_ylabel("Total Alerts Fired (10 windows)")
    ax2.set_title("Anomaly & Threshold Alerts Fired")
    for b in ab:
        ax2.text(b.get_x() + b.get_width() / 2, b.get_height() + 1, f"{int(b.get_height())}", ha="center", fontsize=7.5)
    save(fig, "exp_payments_alerts")

    # 4. Time-series across windows for E1 vs E4 vs E5
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.3))
    for exp_id, col, lbl in [("E1", "#10b981", "E1 Normal"), ("E3", "#f59e0b", "E3 Heavy Sale"), ("E4", "#ef4444", "E4 Extreme")]:
        sub = windows[windows["experiment_id"] == exp_id]
        ax1.plot(sub["window_idx"], sub["p95_latency_ms"], marker="o", linewidth=1.8, color=col, label=lbl)
        ax2.plot(sub["window_idx"], sub["z_score"], marker="s", linewidth=1.8, color=col, label=lbl)
    ax1.set_xlabel("Window Index (10s each)")
    ax1.set_ylabel("P95 Latency (ms)")
    ax1.set_title("P95 Latency Evolution Over Windows")
    ax1.legend(fontsize=7.5)
    ax2.axhline(2.5, color="#111827", linestyle="--", linewidth=1, label="Spike Threshold Z=2.5")
    ax2.set_xlabel("Window Index (10s each)")
    ax2.set_ylabel("Rolling Z-Score")
    ax2.set_title("Z-Score Traffic Spike Detection")
    ax2.legend(fontsize=7.5)
    save(fig, "exp_timeseries")

    # 5. Batch vs Streaming Time-to-First-Insight
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(8.2, 3.3))
    n_labels = [f"{int(v):,}" for v in bvs["dataset_events"]]
    xb = np.arange(len(bvs))
    ax1.bar(xb - 0.18, bvs["batch_time_to_first_insight_ms"], width=0.35, color="#64748b", label="Batch (Wait for Full Dataset)")
    ax1.bar(xb + 0.18, bvs["stream_time_to_first_insight_ms"], width=0.35, color="#2563eb", label="Streaming (First 500-event Window)")
    ax1.set_xticks(xb)
    ax1.set_xticklabels(n_labels)
    ax1.set_xlabel("Dataset Size (events)")
    ax1.set_ylabel("Time to First Insight (ms)")
    ax1.set_title("Time to First Actionable Insight")
    ax1.legend(fontsize=7)

    ax2.plot(xb, bvs["batch_total_ms"], marker="o", linewidth=2, color="#64748b", label="Batch Total (ms)")
    ax2.plot(xb, bvs["stream_total_ms"], marker="s", linewidth=2, color="#2563eb", label="Streaming Total (ms)")
    ax2.set_xticks(xb)
    ax2.set_xticklabels(n_labels)
    ax2.set_xlabel("Dataset Size (events)")
    ax2.set_ylabel("Total Processing Time (ms)")
    ax2.set_title("Total Processing Duration Comparison")
    ax2.legend(fontsize=7.5)
    save(fig, "exp_batch_vs_streaming")

    # 6. Partition Scaling (CPython GIL empirical result)
    fig, ax1 = plt.subplots(figsize=(6.8, 3.1))
    xp = np.arange(len(parts))
    p_bars = ax1.bar(xp, parts["wall_time_ms"], width=0.45, color="#0ea5e9", label="Wall-Clock Time (ms)")
    ax1.set_xticks(xp)
    ax1.set_xticklabels([f"{int(p)} Partition(s)" for p in parts["partitions"]])
    ax1.set_ylabel("Wall-Clock Time for 24,000 Events (ms)")
    ax1.set_title("In-Process Thread Partition Test (Demonstrating CPython GIL Overhead)")
    for b in p_bars:
        ax1.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.0, f"{b.get_height():.1f} ms", ha="center", fontsize=8)
    ax1.set_ylim(0, parts["wall_time_ms"].max() * 1.25)
    save(fig, "exp_partition_scaling")

    # 7. Inventory & Revenue summary from E6 (Inventory Depletion)
    fig, ax = plt.subplots(figsize=(7.2, 3.2))
    ax.bar(x, summary["total_revenue"] / 1e6, color="#0f766e", width=0.52)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.5)
    ax.set_ylabel("Total Flash-Sale Revenue (INR Millions)")
    ax.set_title("Cumulative Revenue Generated Across Experiments E1–E6")
    for idx, val in enumerate(summary["total_revenue"] / 1e6):
        ax.text(idx, val + 0.8, f"₹{val:.1f}M", ha="center", fontsize=7)
    save(fig, "exp_revenue")


if __name__ == "__main__":
    main()
