from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.time import utcnow
from backend.app.models import (
    Device,
    MLPrediction,
    PatientDeviceAssignment,
    RiskHistory,
    SensorReading,
)
from backend.app.schemas import TelemetryPacket
from backend.app.schemas.collection import SENSOR_LOCATIONS
from backend.app.services.alert_service import AlertService
from backend.app.services.calibration import runtime_pressure_metadata
from backend.app.services.log_service import write_log
from backend.app.services.ml_inference import MLInferenceService
from backend.app.services.risk_engine import RuleBasedRiskEngine


class TelemetryService:
    def __init__(self) -> None:
        self.risk_engine = RuleBasedRiskEngine()
        self.alerts = AlertService()
        self.ml = MLInferenceService()

    def ingest(self, db: Session, packet: TelemetryPacket) -> dict[str, object]:
        sensors = packet.sensors()
        if len(sensors) != 4:
            raise ValueError(
                "Current hardware requires exactly four physical pressure sensors"
            )
        if len(sensors) != 4 or {(s.sensorId, s.zone) for s in sensors} != set(
            SENSOR_LOCATIONS
        ):
            raise ValueError(
                "Detection requires exactly P1-P4 in their four physical corner zones"
            )
        device = db.scalar(select(Device).where(Device.device_uid == packet.deviceId))
        if device is None:
            device = Device(device_uid=packet.deviceId)
            db.add(device)
            db.flush()
        device.connection_status = "online"
        device.last_seen_at = utcnow()
        assignment = db.scalar(
            select(PatientDeviceAssignment).where(
                PatientDeviceAssignment.device_id == device.id,
                PatientDeviceAssignment.status == "active",
            )
        )
        patient_id = assignment.patient_id if assignment else None
        assignment_id = assignment.id if assignment else None
        timestamp = packet.timestamp or utcnow()
        environment = packet.environment_packet()
        source = (
            "simulation"
            if packet.system.mode.upper() == "SIMULATION"
            or packet.system.mode.lower() == "simulation"
            or device.is_simulated
            else "hardware"
        )
        stored_readings = []
        for sensor in sensors:
            if sensor.raw < 0 or sensor.raw > 4095:
                raise ValueError(f"Invalid raw reading for {sensor.sensorId}")
            reading = SensorReading(
                device_id=device.id,
                patient_id=patient_id,
                assignment_id=assignment_id,
                timestamp=timestamp,
                sequence_number=packet.sequenceNumber,
                sensor_id=sensor.sensorId,
                zone=sensor.zone,
                raw_value=sensor.raw,
                filtered_value=sensor.value,
                status=sensor.status,
                temperature_celsius=environment.celsius,
                source=source,
            )
            db.add(reading)
            stored_readings.append(reading)
        risk_data = (
            packet.risk.model_dump()
            if packet.risk
            else self.risk_engine.score(
                sensors, environment.celsius, packet.system.faults
            )
        )
        risk = RiskHistory(
            device_id=device.id,
            patient_id=patient_id,
            assignment_id=assignment_id,
            timestamp=timestamp,
            pressure_score=float(risk_data.get("pressureScore", 0.0)),
            pressure_duration_score=packet.risk.duration_value
            if packet.risk
            else float(
                risk_data.get(
                    "pressureDurationScore", risk_data.get("durationScore", 0.0)
                )
            ),
            temperature_score=float(risk_data.get("temperatureScore", 0.0)),
            movement_score=float(risk_data.get("movementScore", 0.0)),
            pressure_trend_score=float(risk_data.get("pressureTrendScore", 0.0)),
            pressure_distribution_score=float(
                risk_data.get("pressureDistributionScore", 0.0)
            ),
            overall_risk_score=float(risk_data.get("overallRiskScore", 0.0)),
            risk_level=str(risk_data.get("riskLevel", "LOW")).upper(),
            source=source,
        )
        db.add(risk)
        db.flush()
        ml_result = self.ml.predict(packet, source)
        db.add(
            MLPrediction(
                device_id=device.id,
                patient_id=patient_id,
                risk_history_id=risk.id,
                timestamp=timestamp,
                model_name=ml_result.model_name,
                model_version=ml_result.model_version,
                feature_version=ml_result.feature_version,
                status=ml_result.status,
                predicted_risk_level=ml_result.predicted_risk_level,
                probability=ml_result.probability,
                confidence=ml_result.confidence,
                features=ml_result.features,
                message=ml_result.message,
                source=source,
            )
        )
        self._create_alerts(
            db,
            device.id,
            patient_id,
            risk.id,
            packet,
            risk.risk_level,
            risk.overall_risk_score,
            source,
        )
        write_log(
            db,
            source="firmware",
            level="INFO",
            message="Telemetry ingested",
            context={
                "sequenceNumber": packet.sequenceNumber,
                "riskLevel": risk.risk_level,
                "source": source,
                "readingIds": [r.id for r in stored_readings],
                "riskHistoryId": risk.id,
                "systemFaults": packet.system.faults,
            },
            device_id=device.id,
            patient_id=patient_id,
        )
        return {
            "deviceId": device.device_uid,
            "riskLevel": risk.risk_level,
            "overallRiskScore": risk.overall_risk_score,
            "pressureCalibration": runtime_pressure_metadata(),
            "mlPrediction": {
                "status": ml_result.status,
                "riskLevel": ml_result.predicted_risk_level,
                "confidence": ml_result.confidence,
                "modelName": ml_result.model_name,
                "modelVersion": ml_result.model_version,
                "message": ml_result.message,
            },
        }

    def _create_alerts(
        self,
        db: Session,
        device_id: str,
        patient_id: str | None,
        risk_id: str,
        packet: TelemetryPacket,
        risk_level: str,
        score: float,
        source: str,
    ) -> None:
        if risk_level in {"HIGH", "EMERGENCY"}:
            self.alerts.raise_alert(
                db,
                device_id=device_id,
                patient_id=patient_id,
                risk_history_id=risk_id,
                alert_type="pressure",
                severity="critical" if risk_level == "EMERGENCY" else "warning",
                title=f"{risk_level.title()} pressure risk",
                message="RiskEngine detected a controlled prototype pressure-risk condition. This output is not a medical diagnosis.",
                context={
                    "score": score,
                    "riskLevel": risk_level,
                    "source": source,
                },
            )
        env = packet.environment_packet()
        if env.available and env.celsius is not None and env.celsius >= 34.0:
            self.alerts.raise_alert(
                db,
                device_id=device_id,
                patient_id=patient_id,
                risk_history_id=risk_id,
                alert_type="temperature",
                severity="warning",
                title="High temperature",
                message="Optional temperature sensor reported high temperature.",
                context={"temperatureC": env.celsius},
            )
        if packet.system.faults:
            self.alerts.raise_alert(
                db,
                device_id=device_id,
                patient_id=patient_id,
                alert_type="system",
                severity="critical",
                title="Device fault",
                message="Firmware reported one or more faults.",
                context={"faults": packet.system.faults},
            )
