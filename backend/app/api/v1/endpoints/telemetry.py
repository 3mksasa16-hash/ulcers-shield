from __future__ import annotations

import logging
from datetime import datetime
from typing import Annotated
from types import SimpleNamespace

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.api.v1.endpoints.sessions import transact
from backend.app.core.time import utcnow
from backend.app.core.device_identity import (
    PICO_2W_BOARD,
    PICO_2W_SOURCE,
    device_source,
)
from backend.app.db.session import get_db
from backend.app.models import (
    CollectionSample,
    CollectionSession,
    Device,
    Log,
    MLPrediction,
    PatientDeviceAssignment,
    RiskHistory,
    SensorReading,
)
from backend.app.schemas import TelemetryPacket
from backend.app.schemas.collection import V2TelemetryPacket
from backend.app.services.calibration import runtime_pressure_metadata
from backend.app.services.alert_service import AlertService
from backend.app.services.collection_service import ingest_sample, utc_iso
from backend.app.services.log_service import write_log
from backend.app.services.telemetry_service import TelemetryService
from backend.app.services.risk_engine import RuleBasedRiskEngine

router = APIRouter(prefix="/devices", tags=["Telemetry"])
service = TelemetryService()
logger = logging.getLogger(__name__)
DbSession = Annotated[Session, Depends(get_db)]


def _ingest_v2_and_mirror(db: Session, session_id: str, packet: V2TelemetryPacket):
    """Persist collection first, then mirror hardware data to legacy dashboard tables."""
    result = ingest_sample(db, session_id, packet)
    if packet.source == "hardware":
        sample = db.get(CollectionSample, result["sample_id"])
        try:
            # Keep the accepted collection sample in the outer transaction. If
            # an optional legacy dashboard write fails, roll back only that
            # mirror savepoint so v2 collection ingestion still succeeds.
            with db.begin_nested():
                _mirror_hardware_packet(
                    db, session_id, packet, sample.timestamp if sample else None
                )
        except Exception:
            logger.exception(
                "V2 hardware sample accepted but dashboard mirror failed for %s",
                packet.deviceId,
            )
            result["dashboardMirror"] = "failed"
        else:
            result["dashboardMirror"] = "updated"
    return result


def _mirror_hardware_packet(
    db: Session,
    session_id: str,
    packet: V2TelemetryPacket,
    sample_timestamp: datetime | None,
) -> None:
    device = db.scalar(select(Device).where(Device.device_uid == packet.deviceId))
    if device is None:
        device = Device(
            device_uid=packet.deviceId,
            hardware_board=PICO_2W_BOARD,
            pressure_sensor_count=4,
            is_simulated=False,
        )
        db.add(device)
        db.flush()
    device.hardware_board = PICO_2W_BOARD
    device.pressure_sensor_count = 4
    device.connection_status = "online"
    timestamp = sample_timestamp or packet.timestamp or utcnow()
    device.last_seen_at = timestamp
    device.is_simulated = False

    assignment = db.scalar(
        select(PatientDeviceAssignment).where(
            PatientDeviceAssignment.device_id == device.id,
            PatientDeviceAssignment.status == "active",
        )
    )
    patient_id = assignment.patient_id if assignment else None
    assignment_id = assignment.id if assignment else None
    environment = packet.temperature
    temperature_celsius = (
        environment.celsius if environment and environment.available else None
    )
    temperature_humidity = (
        environment.humidityPercent if environment and environment.available else None
    )

    # RiskEngine only consumes normalized values, fault status, temperature and
    # pressure/ADC faults. Clock and network status faults are not pressure risk.
    risk_inputs = [
        SimpleNamespace(
            value=sensor.normalized if sensor.normalized is not None else 0.0,
            status=sensor.status,
        )
        for sensor in packet.pressureSensors
    ]
    risk_faults = [
        fault for fault in packet.system.faults
        if fault in {"sensor_fault", "adc_fault"}
    ]
    risk_data = RuleBasedRiskEngine().score(
        risk_inputs, temperature_celsius, risk_faults
    )

    readings = []
    for sensor in packet.pressureSensors:
        # The legacy table requires a numeric normalized value; faulted v2
        # readings remain represented as null in the authoritative collection.
        if sensor.status == "fault" or sensor.normalized is None or sensor.raw is None:
            continue
        reading = SensorReading(
            device_id=device.id,
            patient_id=patient_id,
            assignment_id=assignment_id,
            timestamp=timestamp,
            sequence_number=packet.sequenceNumber,
            sensor_id=sensor.sensorId,
            zone=sensor.zone,
            raw_value=sensor.raw,
            filtered_value=sensor.normalized,
            status=sensor.status,
            temperature_celsius=temperature_celsius,
            source="hardware",
        )
        db.add(reading)
        readings.append(reading)

    risk = RiskHistory(
        device_id=device.id,
        patient_id=patient_id,
        assignment_id=assignment_id,
        timestamp=timestamp,
        pressure_score=float(risk_data["pressureScore"]),
        pressure_duration_score=float(risk_data["pressureDurationScore"]),
        temperature_score=float(risk_data["temperatureScore"]),
        movement_score=float(risk_data["movementScore"]),
        pressure_trend_score=float(risk_data["pressureTrendScore"]),
        pressure_distribution_score=float(risk_data["pressureDistributionScore"]),
        overall_risk_score=float(risk_data["overallRiskScore"]),
        risk_level=str(risk_data["riskLevel"]),
        source="hardware",
    )
    db.add(risk)
    db.flush()

    alerts = AlertService()
    if risk.risk_level in {"HIGH", "EMERGENCY"}:
        alerts.raise_alert(
            db,
            device_id=device.id,
            patient_id=patient_id,
            risk_history_id=risk.id,
            alert_type="pressure",
            severity="critical" if risk.risk_level == "EMERGENCY" else "warning",
            title=f"{risk.risk_level.title()} pressure risk",
            message="RiskEngine detected a prototype pressure-risk condition. This output is not a medical diagnosis.",
            context={
                "riskLevel": risk.risk_level,
                "score": risk.overall_risk_score,
                "source": "hardware",
            },
        )
    if temperature_celsius is not None and temperature_celsius >= 34.0:
        alerts.raise_alert(
            db,
            device_id=device.id,
            patient_id=patient_id,
            risk_history_id=risk.id,
            alert_type="temperature",
            severity="warning",
            title="High temperature",
            message="Optional temperature sensor reported high temperature.",
            context={"temperatureC": temperature_celsius},
        )
    relevant_faults = [
        fault for fault in packet.system.faults
        if fault in {"sensor_fault", "adc_fault"}
    ]
    if relevant_faults:
        alerts.raise_alert(
            db,
            device_id=device.id,
            patient_id=patient_id,
            risk_history_id=risk.id,
            alert_type="system",
            severity="critical",
            title="Device fault",
            message="Firmware reported a pressure-sensor or ADC fault.",
            context={"faults": relevant_faults},
        )

    prediction = packet.onDeviceAi
    if prediction is not None:
        db.add(MLPrediction(
            device_id=device.id,
            patient_id=patient_id,
            risk_history_id=risk.id,
            timestamp=timestamp,
            model_name="Pico 2 W Edge Random Forest",
            model_version=prediction.modelVersion,
            feature_version=prediction.featureVersion,
            status="available",
            predicted_risk_level=prediction.riskClass,
            probability=prediction.probabilities.get(
                prediction.riskClass, prediction.confidence
            ),
            confidence=prediction.confidence,
            features={"probabilities": prediction.probabilities},
            message="Prediction generated on the Pico 2 W; server model was not run.",
            source="hardware",
        ))

    # Keep optional humidity discoverable without changing the preserved ORM
    # schema; authoritative humidity remains in the v2 sample packet.
    write_log(
        db,
        source="firmware",
        level="INFO",
        message="V2 hardware telemetry mirrored to live dashboard",
        context={
            "sequenceNumber": packet.sequenceNumber,
            "sessionId": session_id,
            "riskHistoryId": risk.id,
            "readingIds": [reading.id for reading in readings],
            "humidityPercent": temperature_humidity,
            "onDeviceAi": prediction.model_dump(mode="json") if prediction else None,
            "systemFaults": packet.system.faults,
        },
        device_id=device.id,
        patient_id=patient_id,
    )


@router.post("/{device_id}/telemetry")
def ingest_telemetry(
    device_id: str,
    packet: V2TelemetryPacket | TelemetryPacket,
    db: DbSession,
    session_id: str | None = None,
) -> dict[str, object]:
    if packet.deviceId != device_id:
        raise HTTPException(status_code=400, detail="deviceId mismatch")
    if isinstance(packet, V2TelemetryPacket):
        if not session_id:
            raise HTTPException(
                status_code=422,
                detail="v2 collection requires session_id; start a session first",
            )
        return transact(
            db, lambda: _ingest_v2_and_mirror(db, session_id, packet)
        )
    if session_id:
        raise HTTPException(
            status_code=422,
            detail="v1 is detection-only; collection sessions require explicit v2 source and ADC metadata",
        )
    try:
        result = service.ingest(db, packet)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    db.commit()
    return {"status": "accepted", **result}


@router.get("/{device_id}/telemetry/latest")
def latest_telemetry(
    device_id: str,
    db: DbSession,
) -> dict[str, object]:
    device = db.scalar(select(Device).where(Device.device_uid == device_id)) or db.get(
        Device, device_id
    )
    sample = db.scalar(
        select(CollectionSample)
        .join(CollectionSession, CollectionSample.session_id == CollectionSession.session_id)
        .where(CollectionSession.device_id == device_id)
        .order_by(desc(CollectionSample.received_at), desc(CollectionSample.sample_id))
        .limit(1)
    )
    if sample is not None:
        packet = sample.packet or {}
        pressure_sensors = packet.get("pressureSensors", [])
        readings = [
            {
                "sensorId": sensor.get("sensorId"),
                "zone": sensor.get("zone"),
                "value": sensor.get("normalized") if sensor.get("status") != "fault" else None,
                "timestamp": utc_iso(sample.timestamp),
                "source": sample.source,
                "status": sensor.get("status"),
            }
            for sensor in pressure_sensors
        ]
        environment = packet.get("temperature") or {}
        source_id = device_source(
            device_id,
            device.hardware_board if device else None,
            packet_source=sample.source,
        )
        mirrored_risk = None
        if device is not None:
            mirrored_risk = db.scalar(
                select(RiskHistory)
                .where(
                    RiskHistory.device_id == device.id,
                    RiskHistory.source == sample.source,
                    RiskHistory.timestamp == sample.timestamp,
                )
                .order_by(desc(RiskHistory.timestamp))
                .limit(1)
            )
        received_at = utc_iso(sample.received_at)
        server_time = utcnow()
        age = max(0.0, (server_time - datetime.fromisoformat(
            received_at.replace("Z", "+00:00"))).total_seconds())
        return {
            "deviceId": device_id,
            "timestamp": utc_iso(sample.timestamp),
            "receivedAt": received_at,
            "serverTime": utc_iso(server_time),
            "receiptAgeSeconds": age,
            "freshnessKnown": True,
            "sequenceNumber": sample.sequence_number,
            "source": sample.source,
            "deviceSource": source_id,
            "hardwareBoard": (
                "Software simulation" if source_id == "simulation"
                else PICO_2W_BOARD if source_id == PICO_2W_SOURCE else None
            ),
            "sessionId": sample.session_id,
            "sessionNote": "v2 collection telemetry includes on-device RF output; no backend inference was substituted",
            "systemFaults": (packet.get("system") or {}).get("faults", []),
            "risk": {
                "deviceId": device_id,
                "riskLevel": mirrored_risk.risk_level,
                "overallRiskScore": mirrored_risk.overall_risk_score,
                "pressureScore": mirrored_risk.pressure_score,
                "pressureDurationScore": mirrored_risk.pressure_duration_score,
                "temperatureScore": mirrored_risk.temperature_score,
                "movementScore": mirrored_risk.movement_score,
                "pressureTrendScore": mirrored_risk.pressure_trend_score,
                "pressureDistributionScore": mirrored_risk.pressure_distribution_score,
                "timestamp": utc_iso(mirrored_risk.timestamp),
            } if mirrored_risk else None,
            "onDeviceAi": packet.get("onDeviceAi"),
            "temperatureCelsius": environment.get("celsius") if environment.get("available") else None,
            "humidityPercent": environment.get("humidityPercent") if environment.get("available") else None,
            "readings": readings,
            "pressureCalibration": runtime_pressure_metadata(),
        }
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    receipt = db.scalar(
        select(Log)
        .where(Log.device_id == device.id, Log.message == "Telemetry ingested")
        .order_by(desc(Log.created_at), desc(Log.id))
    )
    context = (receipt.context or {}) if receipt else {}
    ids = context.get("readingIds", [])
    if ids:
        readings = db.scalars(
            select(SensorReading).where(
                SensorReading.device_id == device.id, SensorReading.id.in_(ids)
            )
        ).all()
    else:
        readings = db.scalars(
            select(SensorReading)
            .where(SensorReading.device_id == device.id)
            .order_by(desc(SensorReading.timestamp))
            .limit(4)
        ).all()
    now = utcnow()
    # Old logs cannot identify an exact packet; never claim their readings are live.
    receipt_known = len(ids) == 4 and len(readings) == 4 and receipt is not None
    received_at = utc_iso(receipt.created_at) if receipt_known else None
    receipt_age = (
        max(
            0.0,
            (
                now - datetime.fromisoformat(received_at.replace("Z", "+00:00"))
            ).total_seconds(),
        )
        if received_at
        else None
    )
    risk = (
        db.get(RiskHistory, context.get("riskHistoryId"))
        if context.get("riskHistoryId")
        else None
    )
    latest_reading = readings[0] if readings else None
    source_id = device_source(
        device.device_uid,
        device.hardware_board,
        is_simulation=device.is_simulated,
        packet_source=latest_reading.source if latest_reading else None,
    )
    return {
        "deviceId": device.device_uid,
        "timestamp": utc_iso(latest_reading.timestamp) if latest_reading else None,
        "receivedAt": received_at,
        "serverTime": utc_iso(now),
        "receiptAgeSeconds": receipt_age,
        "freshnessKnown": receipt_known,
        "sequenceNumber": context.get("sequenceNumber") if receipt_known else None,
        "source": latest_reading.source if latest_reading else None,
        "deviceSource": source_id,
        "hardwareBoard": (
            "Software simulation" if source_id == "simulation"
            else PICO_2W_BOARD if source_id == PICO_2W_SOURCE else device.hardware_board
        ),
        "sessionId": None,
        "sessionNote": "v1 detection-only telemetry has no collection session; v2 remains collection-only",
        "systemFaults": context.get("systemFaults", []),
        "risk": {
            "deviceId": device.device_uid,
            "riskLevel": risk.risk_level,
            "overallRiskScore": risk.overall_risk_score,
            "pressureScore": risk.pressure_score,
            "pressureDurationScore": risk.pressure_duration_score,
            "temperatureScore": risk.temperature_score,
            "pressureTrendScore": risk.pressure_trend_score,
            "pressureDistributionScore": risk.pressure_distribution_score,
            "timestamp": utc_iso(risk.timestamp),
        }
        if risk and risk.device_id == device.id
        else None,
        "onDeviceAi": None,
        "temperatureCelsius": latest_reading.temperature_celsius
        if latest_reading
        else None,
        "humidityPercent": None,
        "readings": [
            {
                "sensorId": reading.sensor_id,
                "zone": reading.zone,
                "value": reading.filtered_value if reading.status != "fault" else None,
                "timestamp": utc_iso(reading.timestamp),
                "source": reading.source,
                "status": reading.status,
            }
            for reading in readings
        ],
        "pressureCalibration": runtime_pressure_metadata(),
    }


@router.get("/{device_id}/telemetry")
def telemetry_history(
    device_id: str, db: DbSession, limit: int = 200
) -> list[dict[str, object]]:
    device = db.scalar(select(Device).where(Device.device_uid == device_id)) or db.get(
        Device, device_id
    )
    if device is None:
        raise HTTPException(status_code=404, detail="Device not found")
    readings = db.scalars(
        select(SensorReading)
        .where(SensorReading.device_id == device.id)
        .order_by(desc(SensorReading.timestamp))
        .limit(min(limit, 1000))
    ).all()
    return [
        {
            "sensorId": reading.sensor_id,
            "zone": reading.zone,
            "value": reading.filtered_value if reading.status != "fault" else None,
            "raw": reading.raw_value,
            "timestamp": utc_iso(reading.timestamp),
            "temperatureCelsius": reading.temperature_celsius,
            "source": reading.source,
            "status": reading.status,
            "sequenceNumber": reading.sequence_number,
        }
        for reading in readings
    ]
