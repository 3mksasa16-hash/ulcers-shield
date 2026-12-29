from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.time import utcnow
from backend.app.models import Device
from backend.app.schemas import DeviceRegister, HeartbeatPacket


class DeviceService:
    def register(self, db: Session, packet: DeviceRegister) -> Device:
        device = db.scalar(select(Device).where(Device.device_uid == packet.deviceId))
        hardware = packet.hardware or {}
        if device is None:
            device = Device(device_uid=packet.deviceId)
            db.add(device)
            db.flush()
        device.firmware_version = packet.firmwareVersion
        device.hardware_board = hardware.get("board", device.hardware_board)
        device.pressure_sensor_count = int(hardware.get("pressureSensorCount", device.pressure_sensor_count))
        device.temperature_sensor_type = hardware.get("environmentSensor", device.temperature_sensor_type)
        device.connection_status = "online"
        device.last_seen_at = utcnow()
        device.is_simulated = packet.isSimulation
        return device

    def heartbeat(self, db: Session, packet: HeartbeatPacket) -> Device:
        device = db.scalar(select(Device).where(Device.device_uid == packet.deviceId))
        if device is None:
            device = Device(device_uid=packet.deviceId)
            db.add(device)
        device.connection_status = "online"
        device.last_seen_at = utcnow()
        return device
