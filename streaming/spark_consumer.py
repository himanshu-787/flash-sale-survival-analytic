"""Genuine Apache Spark Structured Streaming consumer (Kafka -> Parquet + PostgreSQL).

Run with:
    spark-submit --packages org.apache.spark:spark-sql-kafka-0-10_2.12:3.5.3,org.postgresql:postgresql:42.7.4 \
        streaming/spark_consumer.py
"""
from __future__ import annotations

import logging
import os

from streaming.transformations import clean_and_enrich_stream

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("flash_sale.spark_stream")


def build_spark_session(app_name: str = "FlashSaleSurvivalStreaming"):
    from pyspark.sql import SparkSession

    return (
        SparkSession.builder
        .appName(app_name)
        .master(os.getenv("SPARK_MASTER", "local[*]"))
        .config("spark.sql.shuffle.partitions", os.getenv("SPARK_SHUFFLE_PARTITIONS", "4"))
        .config("spark.sql.streaming.forceDeleteTempCheckpointLocation", "true")
        .getOrCreate()
    )


def write_window_batch_to_postgres(batch_df, batch_id: int) -> None:
    """Persist each aggregated Spark micro-batch into PostgreSQL via JDBC."""
    jdbc_url = os.getenv("POSTGRES_JDBC_URL", "jdbc:postgresql://postgres:5432/flash_sale")
    pg_user = os.getenv("POSTGRES_USER", "postgres")
    pg_password = os.getenv("POSTGRES_PASSWORD", "")

    if batch_df.rdd.isEmpty():
        return
    logger.info("Writing Spark micro-batch %d (%d rows) to PostgreSQL.", batch_id, batch_df.count())
    (
        batch_df.write
        .format("jdbc")
        .option("url", jdbc_url)
        .option("dbtable", "aggregated_metrics")
        .option("user", pg_user)
        .option("password", pg_password)
        .option("driver", "org.postgresql.Driver")
        .mode("append")
        .save()
    )


def run_streaming_pipeline() -> None:
    from pyspark.sql import functions as F

    bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    topic = os.getenv("KAFKA_TOPIC_EVENTS", "flash-sale-events")
    watermark_delay = os.getenv("SPARK_WATERMARK_DELAY", "15 seconds")
    trigger_interval = os.getenv("SPARK_TRIGGER_INTERVAL", "5 seconds")
    parquet_path = os.getenv("PARQUET_OUTPUT_PATH", "./data/parquet/events")
    checkpoint_path = os.getenv("CHECKPOINT_PATH", "./data/checkpoints/spark_stream")

    spark = build_spark_session()
    spark.sparkContext.setLogLevel("WARN")
    logger.info("Connected Spark Structured Streaming to Kafka %s topic=%s", bootstrap, topic)

    raw_df = (
        spark.readStream
        .format("kafka")
        .option("kafka.bootstrap.servers", bootstrap)
        .option("subscribe", topic)
        .option("startingOffsets", "latest")
        .option("failOnDataLoss", "false")
        .load()
    )

    clean_df = clean_and_enrich_stream(raw_df, watermark_delay=watermark_delay)

    # Sink 1: Partitioned Apache Parquet historical archive
    parquet_query = (
        clean_df.writeStream
        .format("parquet")
        .option("path", parquet_path)
        .option("checkpointLocation", f"{checkpoint_path}_parquet")
        .partitionBy("event_date")
        .outputMode("append")
        .trigger(processingTime=trigger_interval)
        .start()
    )

    # Sink 2: Event-time 10-second tumbling window metrics -> PostgreSQL
    windowed = (
        clean_df
        .groupBy(
            F.window(F.col("event_ts"), "10 seconds"),
            F.coalesce(F.col("scenario"), F.lit("normal")).alias("scenario"),
        )
        .agg(
            F.count("*").alias("total_events"),
            (F.count("*") / F.lit(10.0)).alias("events_per_second"),
            F.approx_count_distinct("session_id").alias("active_users"),
            F.sum(F.when(F.col("event_type") == "order_created", 1).otherwise(0)).alias("orders_created"),
            (F.sum(F.when(F.col("event_type") == "order_created", 1).otherwise(0)) * F.lit(6.0)).alias("orders_per_minute"),
            F.sum(F.when(F.col("event_type") == "payment_success", 1).otherwise(0)).alias("payments_success"),
            F.sum(F.when(F.col("event_type") == "payment_failure", 1).otherwise(0)).alias("payments_failed"),
            F.sum(F.when(F.col("event_type") == "payment_success", F.col("order_amount")).otherwise(0.0)).alias("revenue"),
            F.avg("latency_ms").alias("avg_latency_ms"),
            F.expr("percentile_approx(latency_ms, 0.95)").alias("p95_latency_ms"),
            F.expr("percentile_approx(latency_ms, 0.99)").alias("p99_latency_ms"),
            (F.sum("is_error") * F.lit(100.0) / F.count("*")).alias("error_rate_pct"),
            F.approx_count_distinct(F.when(F.col("event_type") == "product_view", F.col("session_id"))).alias("unique_visitors"),
            F.sum(F.when(F.col("event_type") == "add_to_cart", 1).otherwise(0)).alias("carts_created"),
            F.sum(F.when(F.col("event_type") == "checkout_abandonment", 1).otherwise(0)).alias("carts_abandoned"),
        )
        .select(
            F.col("window.start").alias("window_start"),
            F.col("window.end").alias("window_end"),
            "scenario",
            "total_events",
            "events_per_second",
            "active_users",
            "orders_created",
            "orders_per_minute",
            "payments_success",
            "payments_failed",
            F.when(
                (F.col("payments_success") + F.col("payments_failed")) > 0,
                F.col("payments_success") * 100.0 / (F.col("payments_success") + F.col("payments_failed")),
            ).otherwise(100.0).alias("payment_success_pct"),
            F.when(
                F.col("unique_visitors") > 0,
                F.col("payments_success") * 100.0 / F.col("unique_visitors"),
            ).otherwise(0.0).alias("conversion_rate_pct"),
            F.when(
                F.col("carts_created") > 0,
                F.col("carts_abandoned") * 100.0 / F.col("carts_created"),
            ).otherwise(0.0).alias("abandonment_pct"),
            F.when(
                F.col("payments_success") > 0,
                F.col("revenue") / F.col("payments_success"),
            ).otherwise(0.0).alias("avg_order_value"),
            "revenue",
            "avg_latency_ms",
            "p95_latency_ms",
            "p99_latency_ms",
            "error_rate_pct",
            F.lit(0.0).alias("z_score"),
            F.when(F.col("error_rate_pct") >= 8.0, F.lit("CRITICAL"))
            .when(F.col("error_rate_pct") >= 3.0, F.lit("DEGRADED"))
            .otherwise(F.lit("HEALTHY")).alias("health_status"),
            F.lit("spark_kafka").alias("pipeline_mode"),
        )
    )

    metrics_query = (
        windowed.writeStream
        .foreachBatch(write_window_batch_to_postgres)
        .option("checkpointLocation", f"{checkpoint_path}_metrics")
        .outputMode("update")
        .trigger(processingTime=trigger_interval)
        .start()
    )

    logger.info("Spark Structured Streaming queries running. Awaiting termination...")
    spark.streams.awaitAnyTermination()


if __name__ == "__main__":
    run_streaming_pipeline()
