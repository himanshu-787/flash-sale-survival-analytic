"""Environment-driven application configuration (no hardcoded secrets)."""
from __future__ import annotations

import os
from pathlib import Path
from typing import List

REPO_ROOT = Path(__file__).resolve().parents[2]


class Settings:
    APP_TITLE: str = "Flash Sale Survival, Monitoring & Analytics API"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = os.getenv("APP_ENV", "development")
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{(REPO_ROOT / 'data' / 'flash_sale.db').as_posix()}",
    )
    PARQUET_OUTPUT_PATH: str = os.getenv(
        "PARQUET_OUTPUT_PATH",
        str(REPO_ROOT / "data" / "parquet" / "events"),
    )
    KAFKA_BOOTSTRAP_SERVERS: str = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "")
    CORS_ORIGINS: List[str] = [
        o.strip()
        for o in os.getenv(
            "CORS_ORIGINS",
            "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000",
        ).split(",")
        if o.strip()
    ]


settings = Settings()
