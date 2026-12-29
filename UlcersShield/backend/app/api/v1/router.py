from __future__ import annotations

from fastapi import APIRouter

from backend.app.api.v1.endpoints import alerts, auth, devices, health, ml, patients, reports, risk, sessions, simulation, telemetry

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(patients.router)
api_router.include_router(devices.router)
api_router.include_router(telemetry.router)
api_router.include_router(sessions.router)
api_router.include_router(risk.router)
api_router.include_router(alerts.router)
api_router.include_router(reports.router)
api_router.include_router(simulation.router)
api_router.include_router(ml.router)
