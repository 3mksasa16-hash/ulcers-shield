from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.db.session import get_db
from backend.app.schemas import DeviceRegister, SimulationRequest
from backend.app.services.device_service import DeviceService
from backend.app.services.simulation_service import SimulationService
from backend.app.services.telemetry_service import TelemetryService

router = APIRouter(prefix="/simulation", tags=["Simulation"])


@router.post("/telemetry")
def generate_simulation(payload: SimulationRequest, db: Session = Depends(get_db)) -> dict[str, object]:
    if not get_settings().simulation_enabled:
        raise HTTPException(status_code=403, detail="Simulation is disabled")
    DeviceService().register(db, DeviceRegister(deviceId=payload.device_id, firmwareVersion="simulation", isSimulation=True, hardware={"board": "SIMULATION", "pressureSensorCount": 4, "environmentSensor": "DHT11_OPTIONAL"}))
    telemetry = TelemetryService()
    results = []
    for packet in SimulationService().generate_packets(payload):
        results.append(telemetry.ingest(db, packet))
    db.commit()
    return {"mode": "SIMULATION", "samples": len(results), "latest": results[-1] if results else None}
