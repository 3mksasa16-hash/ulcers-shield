from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.app.core.device_identity import DEFAULT_DEVICE_ID, PICO_2W_BOARD


class Role(StrEnum):
    administrator = "administrator"
    caregiver = "caregiver"
    viewer = "viewer"


class RiskLevel(StrEnum):
    low = "LOW"
    medium = "MEDIUM"
    high = "HIGH"
    emergency = "EMERGENCY"


class PressureSensorPacket(BaseModel):
    """V1 transport counts; native ADC codes use the separate v2 collection contract."""
    sensorId: str
    zone: str
    raw: int = Field(ge=0, le=4095)
    filtered: float | None = Field(default=None, ge=0.0, le=1.0)
    normalized: float | None = Field(default=None, ge=0.0, le=1.0)
    status: str = "normal"
    @property
    def value(self) -> float:
        return self.filtered if self.filtered is not None else self.normalized if self.normalized is not None else self.raw / 4095.0


class RiskPacket(BaseModel):
    """Deterministic scores for controlled prototype pressure-risk conditions."""
    pressureScore: float = Field(ge=0.0, le=1.0)
    durationScore: float | None = Field(default=None, ge=0.0, le=1.0)
    pressureDurationScore: float | None = Field(default=None, ge=0.0, le=1.0)
    temperatureScore: float = Field(default=0.0, ge=0.0, le=1.0)
    movementScore: float = Field(default=0.0, ge=0.0, le=1.0)
    pressureTrendScore: float = Field(default=0.0, ge=0.0, le=1.0)
    pressureDistributionScore: float = Field(default=0.0, ge=0.0, le=1.0)
    overallRiskScore: float = Field(ge=0.0, le=1.0)
    riskLevel: str = Field(description="LOW, MEDIUM, HIGH, or EMERGENCY prototype pressure-risk condition; not a medical diagnosis or confirmed tissue injury")

    @property
    def duration_value(self) -> float:
        return self.pressureDurationScore if self.pressureDurationScore is not None else self.durationScore or 0.0


class TemperaturePacket(BaseModel):
    available: bool = False
    celsius: float | None = None
    humidityPercent: float | None = None


class SystemPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    deviceState: str
    wifiRssi: int | None = None
    uptimeSeconds: int | None = Field(default=None, ge=0)
    faults: list[str] = Field(default_factory=list)
    mode: str = "hardware"

    @field_validator("deviceState")
    @classmethod
    def detection_state_only(cls, value: str) -> str:
        if any(token in value.lower() for token in ("pump", "battery", "actuator")):
            raise ValueError("actuator and battery states are retired")
        return value

    @field_validator("faults")
    @classmethod
    def detection_faults_only(cls, values: list[str]) -> list[str]:
        if any(any(token in value.lower() for token in ("pump", "battery", "actuator", "emergency_stop")) for value in values):
            raise ValueError("actuator and battery faults are retired")
        return values


class TelemetryPacket(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schemaVersion: str = "1.0"
    packetType: str = "telemetry"
    deviceId: str
    timestamp: datetime | None = None
    sequenceNumber: int | None = Field(default=None, ge=0)
    pressureSensors: list[PressureSensorPacket] | None = None
    pressure: dict[str, Any] | None = None
    risk: RiskPacket | None = None
    temperature: TemperaturePacket | None = None
    environment: TemperaturePacket | None = None
    system: SystemPacket

    @field_validator("packetType")
    @classmethod
    def validate_packet_type(cls, value: str) -> str:
        if value != "telemetry":
            raise ValueError("packetType must be telemetry")
        return value

    @field_validator("schemaVersion")
    @classmethod
    def validate_schema_version(cls, value: str) -> str:
        if value != "1.0":
            raise ValueError("This is the v1 detection contract; use the v2 collection contract for schema 2.0")
        return value

    def sensors(self) -> list[PressureSensorPacket]:
        if self.pressureSensors is not None:
            return self.pressureSensors
        if self.pressure and isinstance(self.pressure.get("sensors"), list):
            return [PressureSensorPacket(**sensor) for sensor in self.pressure["sensors"]]
        return []

    def environment_packet(self) -> TemperaturePacket:
        return self.temperature or self.environment or TemperaturePacket(available=False)


class DeviceRegister(BaseModel):
    deviceId: str = DEFAULT_DEVICE_ID
    firmwareVersion: str | None = None
    hardware: dict[str, Any] = Field(
        default_factory=lambda: {
            "board": PICO_2W_BOARD,
            "pressureSensorCount": 4,
            "environmentSensor": "DHT11_OPTIONAL",
        }
    )
    capabilities: dict[str, bool] = Field(default_factory=dict)
    isSimulation: bool = False

    @field_validator("hardware")
    @classmethod
    def detection_hardware_only(cls, value: dict[str, Any]) -> dict[str, Any]:
        if any("pump" in key.lower() or "battery" in key.lower() or "actuator" in key.lower() for key in value):
            raise ValueError("actuator and battery hardware are retired")
        return value


class HeartbeatPacket(BaseModel):
    schemaVersion: str = "1.0"
    packetType: str = "heartbeat"
    deviceId: str
    timestamp: datetime | None = None
    deviceState: str
    wifiRssi: int | None = None
    uptimeSeconds: int | None = Field(default=None, ge=0)


class UserCreate(BaseModel):
    email: str
    password: str = Field(min_length=8)
    role: Role = Role.viewer


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    role: str
    is_active: bool


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class PatientCreate(BaseModel):
    display_name: str
    external_reference: str | None = None
    date_of_birth: str | None = None
    risk_notes: str | None = None


class PatientRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    display_name: str
    external_reference: str | None = None
    date_of_birth: str | None = None
    risk_notes: str | None = None


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    device_id: str
    patient_id: str | None = None
    type: str
    severity: str
    status: str
    title: str
    message: str
    context: dict[str, Any] | None = None
    created_at: datetime


class ReportRequest(BaseModel):
    patient_id: str | None = None
    device_id: str | None = None
    report_type: str = "prototype_summary"


class SimulationRequest(BaseModel):
    device_id: str = DEFAULT_DEVICE_ID
    samples: int = Field(default=12, ge=1, le=500)
    scenario: str | None = None
    high_pressure: bool = False
    high_temperature: bool = False

    @field_validator("scenario")
    @classmethod
    def reject_retired_battery_scenario(cls, value: str | None) -> str | None:
        if value and value.strip().lower() == "low_battery":
            raise ValueError("low_battery is no longer an active simulation scenario")
        return value


class ApiMessage(BaseModel):
    message: str
