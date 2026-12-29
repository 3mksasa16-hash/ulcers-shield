from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.db.session import get_db
from backend.app.core.device_identity import (
    DEFAULT_DEVICE_ID,
    PICO_2W_BOARD,
    PICO_2W_SOURCE,
    device_source,
)
from backend.app.models import CollectionSample, CollectionSession, Device
from backend.app.schemas import DeviceRegister, HeartbeatPacket
from backend.app.services.collection_service import utc_iso
from backend.app.core.time import utcnow
from backend.app.services.device_service import DeviceService
from backend.app.services.log_service import write_log

router = APIRouter(prefix="/devices", tags=["Devices"])
service = DeviceService()


def _collection_connection_status(sample):
    received = utc_iso(sample.received_at)
    age = max(0.0, (utcnow() - datetime.fromisoformat(received.replace("Z", "+00:00"))).total_seconds())
    if age > 15:
        return "offline"
    return "online" if sample.is_usable else "fault"


@router.post("/register")
def register(payload: DeviceRegister, db: Session = Depends(get_db)) -> dict[str, str]:
    device = service.register(db, payload)
    write_log(db, source="backend", level="INFO", message="Device registered", device_id=device.id, context={"deviceUid": device.device_uid})
    db.commit()
    return {
        "deviceId": device.device_uid,
        "status": "registered",
        "hardwareBoard": device.hardware_board,
        "source": device_source(
            device.device_uid,
            device.hardware_board,
            is_simulation=device.is_simulated,
        ),
    }


@router.get("")
def list_devices(db: Session = Depends(get_db)) -> list[dict[str, object]]:
    devices = db.scalars(select(Device).order_by(Device.device_uid)).all()
    result = [{
        "id": device.id,
        "deviceUid": device.device_uid,
        "connectionStatus": device.connection_status,
        "lastSeenAt": device.last_seen_at,
        "isSimulation": device.is_simulated,
        "hardwareBoard": device.hardware_board,
        "source": device_source(
            device.device_uid,
            device.hardware_board,
            is_simulation=device.is_simulated,
        ),
    } for device in devices]
    known = {device.device_uid for device in devices}
    latest = db.execute(
        select(CollectionSample, CollectionSession)
        .join(CollectionSession, CollectionSample.session_id == CollectionSession.session_id)
        .order_by(desc(CollectionSample.received_at))
    ).all()
    seen = set()
    for sample, session in latest:
        uid = session.device_id
        if uid in known or uid in seen:
            continue
        seen.add(uid)
        last_seen = utc_iso(sample.received_at)
        source = device_source(uid, packet_source=session.source)
        result.append({"id": uid, "deviceUid": uid,
            "connectionStatus": _collection_connection_status(sample),
            "lastSeenAt": last_seen, "isSimulation": session.source == "simulation",
            "hardwareBoard": PICO_2W_BOARD if source == PICO_2W_SOURCE else None,
            "source": source})
    if DEFAULT_DEVICE_ID not in known and DEFAULT_DEVICE_ID not in seen:
        # Response-only default makes the Pico selectable without inserting or
        # seeding a row in the user's database.
        result.append({
            "id": DEFAULT_DEVICE_ID,
            "deviceUid": DEFAULT_DEVICE_ID,
            "connectionStatus": "unknown",
            "lastSeenAt": None,
            "isSimulation": False,
            "hardwareBoard": PICO_2W_BOARD,
            "source": device_source(DEFAULT_DEVICE_ID, PICO_2W_BOARD),
        })
    return sorted(result, key=lambda device: str(device["deviceUid"]))


@router.get("/{device_id}")
def get_device(device_id: str, db: Session = Depends(get_db)) -> dict[str, object]:
    device = db.scalar(select(Device).where(Device.device_uid == device_id)) or db.get(Device, device_id)
    if device is None:
        sample = db.scalar(
            select(CollectionSample)
            .join(CollectionSession, CollectionSample.session_id == CollectionSession.session_id)
            .where(CollectionSession.device_id == device_id)
            .order_by(desc(CollectionSample.received_at))
            .limit(1)
        )
        if sample is None:
            raise HTTPException(status_code=404, detail="Device not found")
        session = db.get(CollectionSession, sample.session_id)
        source = device_source(device_id, packet_source=session.source if session else None)
        return {"id": device_id, "deviceUid": device_id,
            "connectionStatus": _collection_connection_status(sample),
            "lastSeenAt": utc_iso(sample.received_at),
            "hardwareBoard": (
                "Software simulation" if source == "simulation"
                else PICO_2W_BOARD if source == PICO_2W_SOURCE else None
            ),
            "source": source,
            "pressureSensorCount": 4, "isSimulation": session.source == "simulation"}
    return {"id": device.id, "deviceUid": device.device_uid,
        "connectionStatus": device.connection_status, "lastSeenAt": device.last_seen_at,
        "hardwareBoard": device.hardware_board,
        "source": device_source(device.device_uid, device.hardware_board,
                                 is_simulation=device.is_simulated),
        "pressureSensorCount": device.pressure_sensor_count,
        "isSimulation": device.is_simulated}


@router.post("/{device_id}/heartbeat")
def heartbeat(device_id: str, payload: HeartbeatPacket, db: Session = Depends(get_db)) -> dict[str, str]:
    if payload.deviceId != device_id:
        raise HTTPException(status_code=400, detail="deviceId mismatch")
    device = service.heartbeat(db, payload)
    db.commit()
    return {"deviceId": device.device_uid, "status": "online"}

