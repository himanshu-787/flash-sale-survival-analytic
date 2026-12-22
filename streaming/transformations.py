"""PySpark schema definition, validation, cleaning, and deduplication transforms."""
from __future__ import annotations


def get_event_schema():
    """Return canonical Spark StructType matching event-generator/schemas.py."""
    from pyspark.sql.types import (
        BooleanType,
        DoubleType,
        IntegerType,
        StringType,
        StructField,
        StructType,
    )

    return StructType([
        StructField("event_id", StringType(), nullable=False),
        StructField("event_time", StringType(), nullable=False),
        StructField("session_id", StringType(), nullable=False),
        StructField("user_id", StringType(), nullable=False),
        StructField("product_id", StringType(), nullable=False),
        StructField("event_type", StringType(), nullable=False),
        StructField("status_code", IntegerType(), nullable=False),
        StructField("latency_ms", DoubleType(), nullable=False),
        StructField("order_id", StringType(), nullable=True),
        StructField("quantity", IntegerType(), nullable=True),
        StructField("order_amount", DoubleType(), nullable=True),
        StructField("remaining_stock", IntegerType(), nullable=True),
        StructField("failure_reason", StringType(), nullable=True),
        StructField("scenario", StringType(), nullable=True),
        StructField("partition_key", StringType(), nullable=True),
        StructField("is_duplicate", BooleanType(), nullable=True),
    ])


def clean_and_enrich_stream(raw_kafka_df, watermark_delay: str = "15 seconds"):
    """Parse Kafka JSON payload, validate fields, apply watermark, and deduplicate."""
    from pyspark.sql import functions as F

    schema = get_event_schema()
    parsed = (
        raw_kafka_df
        .selectExpr("CAST(key AS STRING) AS kafka_key", "CAST(value AS STRING) AS json_payload", "timestamp AS kafka_ingest_ts")
        .withColumn("data", F.from_json(F.col("json_payload"), schema))
        .select("kafka_key", "kafka_ingest_ts", "data.*")
        .filter(F.col("event_id").isNotNull() & F.col("event_time").isNotNull() & F.col("event_type").isNotNull())
        .withColumn("event_ts", F.to_timestamp(F.col("event_time")))
        .filter(F.col("event_ts").isNotNull())
        .withColumn("latency_ms", F.when(F.col("latency_ms") < 0, F.lit(0.0)).otherwise(F.col("latency_ms")))
        .withColumn("order_amount", F.coalesce(F.col("order_amount"), F.lit(0.0)))
        .withColumn("quantity", F.coalesce(F.col("quantity"), F.lit(1)))
        .withColumn("is_error", F.when(F.col("status_code") >= 400, F.lit(1)).otherwise(F.lit(0)))
        .withColumn("event_date", F.to_date(F.col("event_ts")))
        .withWatermark("event_ts", watermark_delay)
        .dropDuplicates(["event_id", "event_ts"])
    )
    return parsed
