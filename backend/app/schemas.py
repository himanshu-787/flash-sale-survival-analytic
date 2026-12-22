"""Pydantic request/response schemas."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class SimulationStartRequest(BaseModel):
    scenario: str = Field(default="normal", description="Traffic scenario name")
    rate_eps: Optional[int] = Field(default=None, ge=5, le=2000)
    window_seconds: int = Field(default=5, ge=1, le=60)


class SimulationBatchRequest(BaseModel):
    scenario: str = Field(default="heavy_flash_sale")
    windows: int = Field(default=3, ge=1, le=20)
    events_per_window: Optional[int] = Field(default=None, ge=10, le=5000)
