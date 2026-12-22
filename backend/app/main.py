"""FastAPI entry point for Flash Sale Survival, Monitoring & Analytics."""
from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import settings
from .database import init_db
from .routes import health, metrics, simulation
from .services.simulator import controller


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    controller.seed_initial_demo_data()
    yield
    controller.stop_background()


app = FastAPI(
    title=settings.APP_TITLE,
    version=settings.APP_VERSION,
    description=(
        "REST API serving real-time flash-sale monitoring metrics, checkout funnel analytics, "
        "inventory depletion status, Z-score anomaly alerts, and reproducible scenario controls "
        "(IIIT Raichur CS414 Big Data Analytics)."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS if settings.CORS_ORIGINS else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(metrics.router)
app.include_router(simulation.router)


@app.get("/", tags=["Root"])
def root():
    return {
        "project": settings.APP_TITLE,
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "health": "/health",
        "metrics": "/metrics",
    }
