"""Health check route."""
from __future__ import annotations

from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..services.simulator import controller

router = APIRouter(tags=["Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "service": settings.APP_TITLE,
        "version": settings.APP_VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database_connected": db_ok,
        "database_backend": "postgresql" if settings.DATABASE_URL.startswith("postgresql") else "sqlite",
        "pipeline_mode": "local_stream",
        "kafka_configured": bool(settings.KAFKA_BOOTSTRAP_SERVERS),
        "simulator_running": controller.running,
    }
