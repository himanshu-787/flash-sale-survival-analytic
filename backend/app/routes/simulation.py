"""Interactive simulation control endpoints."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..schemas import SimulationBatchRequest, SimulationStartRequest
from ..services.simulator import controller

router = APIRouter(prefix="/simulate", tags=["Simulation Controls"])


@router.get("/status")
def simulation_status():
    return controller.status()


@router.post("/start")
def simulation_start(req: SimulationStartRequest):
    try:
        controller.start_background(
            scenario=req.scenario,
            rate_eps=req.rate_eps,
            interval_sec=req.window_seconds,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"started": True, **controller.status()}


@router.post("/stop")
def simulation_stop():
    controller.stop_background()
    return {"stopped": True, **controller.status()}


@router.post("/batch")
def simulation_batch(req: SimulationBatchRequest):
    try:
        windows = controller.run_windows(
            scenario=req.scenario,
            windows=req.windows,
            events_per_window=req.events_per_window,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {
        "windows_added": len(windows),
        "latest_window": windows[-1] if windows else None,
        "status": controller.status(),
    }


@router.post("/reset")
def simulation_reset():
    controller.reset_all()
    controller.seed_initial_demo_data()
    return {"reset": True, **controller.status()}
