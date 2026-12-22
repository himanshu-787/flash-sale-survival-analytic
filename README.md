# Flash Sale Survival, Monitoring and Analytics

**Course:** Big Data Analytics (CS414) — Indian Institute of Information Technology Raichur  
**Department:** Department of Computer Science and Engineering  
**Course Instructor:** Dr. Vishal Sharma  
**Academic Year:** 2026–27

### Team Members
1. **Himanshu Yadav** (`CS23B1026`)
2. **Hemant Parte** (`AD23B1022`)
3. **Smaran Reddy** (`CS23B1011`)

---

## 1. Project Overview
E-commerce flash sales generate abrupt, orders-of-magnitude traffic surges as thousands of users concurrently browse products, click listings, update carts, create orders, initiate payments, and deplete limited inventory. Without decoupled ingestion and near-real-time stream analytics, these bursts cause tail-latency spikes, failed transactions, and inventory contention.

This repository implements **Flash Sale Survival, Monitoring and Analytics**, an end-to-end Big Data Analytics system combining:
- **Python Event Generator** (`event-generator/`) with 10 canonical event types and 7 reproducible traffic scenarios (normal, moderate spike, heavy flash sale, extreme traffic, payment failure spike, inventory depletion, and suspicious bot activity).
- **Apache Kafka Ingestion** (`event-generator/producer.py`) with key-based partitioning, retry backoff, gzip compression, and topic provisioning.
- **Apache Spark Structured Streaming** (`streaming/spark_consumer.py`) with schema validation, event-time watermarking, deduplication, tumbling windows, Parquet archival, and PostgreSQL JDBC sink.
- **Local Stream Engine** (`streaming/local_stream_engine.py`) mirroring exact Spark window semantics for zero-dependency execution, unit testing, and reproducible benchmarking when Docker/Kafka brokers are offline.
- **FastAPI Backend** (`backend/`) exposing `/health`, `/metrics`, `/traffic`, `/orders`, `/payments`, `/inventory`, `/products`, `/alerts`, `/analytics`, and `/simulate/*` with SQLAlchemy dual-mode storage (PostgreSQL or SQLite).
- **React + Recharts Dashboard** (`frontend/`) featuring real-time monitoring, conversion funnel analytics, SKU inventory depletion bars, anomaly alerts, and explicit data-source transparency (`LIVE API` vs `Measured Benchmark Snapshot`).
- **Docker Compose Stack** (`docker-compose.yml`) orchestrating KRaft Kafka 3.8, Spark 3.5.3, PostgreSQL 16, FastAPI, and the event generator.

---

## 2. Repository Structure
```text
flash-sale-survival-analytic/
├── event-generator/     # Canonical schemas, 7 scenarios, Kafka producer (+ local JSONL fallback)
├── streaming/           # PySpark Structured Streaming job, transforms, 10 metrics, local stream engine
├── database/            # PostgreSQL DDL (schema.sql) and analytical SQL queries
├── backend/             # FastAPI REST API, SQLAlchemy models, simulation controller, pytest suite
├── frontend/            # React 18 + Vite + TypeScript + Tailwind + Recharts dashboard (Vercel-ready)
├── experiments/         # Reproducible E1-E6, batch-vs-streaming, and partition scaling benchmarks
│   ├── results/         # Genuine measured CSV/JSON outputs
│   └── generate_charts.py
├── docker/              # Dockerfiles for backend, generator, and Spark streaming
├── docs/report/         # Final LaTeX source, compiled PDF report, and figures
└── docker-compose.yml   # Full KRaft Kafka + Spark + PostgreSQL + Backend stack
```

---

## 3. Quick Start

### Option A: Local Zero-Dependency Mode (FastAPI + React + Local Stream Engine)
```bash
# 1. Run backend API (seeds SQLite + Parquet automatically)
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

# 2. Run React dashboard (in another terminal)
cd frontend
npm install
npm run dev
# Open http://localhost:5173
```

### Option B: Full Distributed Stack via Docker Compose (Kafka + Spark + PostgreSQL)
```bash
cp .env.example .env
docker compose up --build
```

### Run Tests & Reproducible Benchmarks
```bash
python -m pytest backend/tests/test_api_and_analytics.py -v
python experiments/benchmark.py
python experiments/generate_charts.py
```

---

## 4. Measured Experimental Summary (152,000 Generated Events)
Executed via `experiments/benchmark.py` using the local stream engine (Python 3.11 + Pandas + PyArrow Parquet):

| Exp | Scenario | Generated | Processed | Engine Tput (EPS) | P95 Latency (ms) | Error % | Payment Success % | Alerts |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **E1** | Normal Traffic | 4,000 | 3,960 | 22,451.6 | 114.8 | 0.53% | 96.28% | 0 |
| **E2** | Moderate Spike | 14,000 | 13,728 | 30,255.3 | 226.1 | 1.57% | 93.06% | 30 |
| **E3** | Heavy Flash Sale | 32,000 | 31,211 | 28,723.0 | 450.1 | 3.82% | 88.45% | 45 |
| **E4** | Extreme Traffic | 60,000 | 57,904 | 26,589.0 | 914.5 | 7.04% | 82.39% | 53 |
| **E5** | Payment Failure Spike | 18,000 | 17,684 | 25,069.6 | 629.3 | 6.03% | **47.88%** | 34 |
| **E6** | Inventory Depletion | 24,000 | 23,614 | 26,745.8 | 378.9 | 7.05% | 93.65% | 45 |

---

## 5. Honest Deployment Notes
- The React dashboard (`frontend/`) is designed for **Vercel** static hosting. Vercel does not host persistent Apache Kafka brokers or Spark Structured Streaming clusters.
- When deployed standalone on Vercel without a live `VITE_API_URL` backend, the dashboard clearly indicates **"Measured Benchmark Snapshot (Offline Mode)"** and displays the real CSV results produced by `experiments/benchmark.py`.
- Full distributed Kafka + Spark + PostgreSQL execution is provided via `docker-compose.yml`.

---

## 6. License
MIT License — see [LICENSE](LICENSE).
