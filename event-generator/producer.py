"""Kafka producer (with retry, keying, partitioning) and local JSONL fallback."""
from __future__ import annotations

import argparse
import json
import logging
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .scenarios import FlashSaleSimulatorEngine, SCENARIOS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("flash_sale.producer")


def create_kafka_producer(bootstrap_servers: str):
    """Initialize kafka-python KafkaProducer with batching, acks, and retries."""
    from kafka import KafkaProducer  # Optional runtime dependency when Kafka broker is active

    return KafkaProducer(
        bootstrap_servers=bootstrap_servers.split(","),
        key_serializer=lambda k: k.encode("utf-8") if k else None,
        value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        acks="all",
        retries=5,
        retry_backoff_ms=200,
        linger_ms=10,
        batch_size=32768,
        compression_type="gzip",
    )


def ensure_kafka_topic(bootstrap_servers: str, topic: str, num_partitions: int = 4, replication_factor: int = 1):
    """Create partitioned Kafka topic if it does not already exist."""
    from kafka.admin import KafkaAdminClient, NewTopic
    from kafka.errors import TopicAlreadyExistsError

    admin = KafkaAdminClient(bootstrap_servers=bootstrap_servers.split(","))
    try:
        admin.create_topics([NewTopic(name=topic, num_partitions=num_partitions, replication_factor=replication_factor)])
        logger.info("Created Kafka topic '%s' with %d partitions.", topic, num_partitions)
    except TopicAlreadyExistsError:
        logger.info("Kafka topic '%s' already exists.", topic)
    finally:
        admin.close()


def run_producer(
    scenario: str,
    mode: str = "local",
    bootstrap_servers: str = "localhost:9092",
    topic: str = "flash-sale-events",
    partitions: int = 4,
    rate_eps: Optional[int] = None,
    duration_seconds: int = 30,
    seed: int = 42,
    output_file: str = "data/generated_events.jsonl",
) -> int:
    if scenario not in SCENARIOS:
        raise ValueError(f"Unknown scenario '{scenario}'. Valid: {list(SCENARIOS.keys())}")

    cfg = SCENARIOS[scenario]
    target_rate = rate_eps or cfg.events_per_second
    engine = FlashSaleSimulatorEngine(seed=seed)

    producer = None
    out_fh = None
    if mode == "kafka":
        ensure_kafka_topic(bootstrap_servers, topic, num_partitions=partitions)
        producer = create_kafka_producer(bootstrap_servers)
        logger.info("Streaming to Kafka topic=%s bootstrap=%s rate=%d eps", topic, bootstrap_servers, target_rate)
    else:
        Path(output_file).parent.mkdir(parents=True, exist_ok=True)
        out_fh = open(output_file, "a", encoding="utf-8")
        logger.info("Writing simulated events to %s (mode=local, rate=%d eps)", output_file, target_rate)

    sent = 0
    failed = 0
    t_start = time.perf_counter()
    try:
        for sec in range(duration_seconds):
            tick_start = time.perf_counter()
            now = datetime.now(timezone.utc)
            batch = engine.generate_batch(scenario, target_rate, base_time=now)
            for evt in batch:
                payload = evt.to_dict()
                if producer is not None:
                    try:
                        producer.send(topic, key=evt.partition_key or evt.product_id, value=payload)
                        sent += 1
                    except Exception as exc:
                        failed += 1
                        logger.warning("Kafka send error: %s", exc)
                else:
                    out_fh.write(json.dumps(payload) + "\n")
                    sent += 1
            if producer is not None:
                producer.flush(timeout=5)
            elapsed = time.perf_counter() - tick_start
            sleep_for = max(0.0, 1.0 - elapsed)
            if sleep_for > 0:
                time.sleep(sleep_for)
            logger.info("[%s] t=%ds/%ds emitted=%d failed=%d", scenario, sec + 1, duration_seconds, sent, failed)
    finally:
        if producer is not None:
            producer.flush()
            producer.close()
        if out_fh is not None:
            out_fh.close()

    total_time = max(1e-6, time.perf_counter() - t_start)
    logger.info("Completed: sent=%d failed=%d elapsed=%.2fs avg_eps=%.1f", sent, failed, total_time, sent / total_time)
    return sent


def main() -> None:
    parser = argparse.ArgumentParser(description="Flash Sale Event Generator & Kafka Producer")
    parser.add_argument("--scenario", default="normal", choices=list(SCENARIOS.keys()))
    parser.add_argument("--mode", default=os.getenv("GENERATOR_MODE", "local"), choices=["local", "kafka"])
    parser.add_argument("--bootstrap-servers", default=os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:9092"))
    parser.add_argument("--topic", default=os.getenv("KAFKA_TOPIC_EVENTS", "flash-sale-events"))
    parser.add_argument("--partitions", type=int, default=int(os.getenv("KAFKA_NUM_PARTITIONS", "4")))
    parser.add_argument("--rate", type=int, default=None, help="Events per second override")
    parser.add_argument("--duration", type=int, default=20, help="Duration in seconds")
    parser.add_argument("--seed", type=int, default=int(os.getenv("GENERATOR_DEFAULT_SEED", "42")))
    parser.add_argument("--output", default="data/generated_events.jsonl")
    args = parser.parse_args()
    run_producer(
        scenario=args.scenario,
        mode=args.mode,
        bootstrap_servers=args.bootstrap_servers,
        topic=args.topic,
        partitions=args.partitions,
        rate_eps=args.rate,
        duration_seconds=args.duration,
        seed=args.seed,
        output_file=args.output,
    )


if __name__ == "__main__":
    main()
